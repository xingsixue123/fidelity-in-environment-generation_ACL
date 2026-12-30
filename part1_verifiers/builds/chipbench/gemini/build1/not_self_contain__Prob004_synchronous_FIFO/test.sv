`timescale 1 ps/1 ps

module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
    if(wenc)
        RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
    if(renc)
        rdata <= RAM_MEM[raddr];
end

endmodule

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic       winc, rinc;
    logic [7:0] wdata;

    logic       wfull_ref,  wfull_dut;
    logic       rempty_ref, rempty_dut;
    logic [7:0] rdata_ref,  rdata_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_ref),
        .rempty (rempty_ref),
        .rdata  (rdata_ref)
    );

    TopModule top_module1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_dut),
        .rempty (rempty_dut),
        .rdata  (rdata_dut)
    );

    wire [9:0] ref_vec = {wfull_ref, rempty_ref, rdata_ref};
    wire [9:0] dut_vec = {wfull_dut, rempty_dut, rdata_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b winc=%b rinc=%b ref=(f=%b e=%b d=%h) dut=(f=%b e=%b d=%h)",
                             $time, rst_n, winc, rinc, wfull_ref, rempty_ref, rdata_ref, wfull_dut, rempty_dut, rdata_dut);
                errors++;
            end
        end
    end

    initial begin
        int i;
        rst_n = 1'b1;
        winc  = 1'b0;
        rinc  = 1'b0;
        wdata = 8'd0;
        #1;
        rst_n = 1'b0;

        // Hold reset across 2 rising edges (accepts both sync and async reset)
        repeat (2) @(posedge clk);
        check_en <= 1'b1;
        rst_n    <= 1'b1;

        // Read attempts while empty (must not corrupt pointer)
        repeat (3) begin
            @(posedge clk);
            rinc <= 1'b1;
        end
        @(posedge clk);
        rinc <= 1'b0;

        // Fill completely (16 entries) + 4 extra write attempts while full
        for (i = 0; i < 20; i++) begin
            @(posedge clk);
            winc  <= 1'b1;
            wdata <= 8'hA0 + i[7:0];
        end
        @(posedge clk);
        winc <= 1'b0;

        // Drain all 16 entries + 3 extra read attempts while empty
        for (i = 0; i < 19; i++) begin
            @(posedge clk);
            rinc <= 1'b1;
        end
        @(posedge clk);
        rinc <= 1'b0;

        // Pre-fill 6 entries, then perform 40 simultaneous read+write cycles (wrap-around!)
        for (i = 0; i < 6; i++) begin
            @(posedge clk);
            winc  <= 1'b1;
            wdata <= 8'h30 + i[7:0];
        end
        for (i = 0; i < 40; i++) begin
            @(posedge clk);
            winc  <= 1'b1;
            rinc  <= 1'b1;
            wdata <= 8'h50 + i[7:0];
        end
        // Drain the 6 entries left
        for (i = 0; i < 6; i++) begin
            @(posedge clk);
            winc <= 1'b0;
            rinc <= 1'b1;
        end
        @(posedge clk);
        rinc <= 1'b0;

        // Mid-run reset while partially full (mask check until post-reset edge so sync/async both pass)
        for (i = 0; i < 5; i++) begin
            @(posedge clk);
            winc  <= 1'b1;
            wdata <= 8'hE0 + i[7:0];
        end
        @(posedge clk);
        winc <= 1'b0;
        check_en <= 1'b0;
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        check_en <= 1'b1;
        rst_n <= 1'b1;

        // Randomized stress (avoid simultaneous winc=1 & rinc=1 when wfull=1)
        repeat (300) begin
            logic w_try, r_try;
            @(posedge clk);
            w_try = ($urandom_range(0, 1) == 1);
            r_try = ($urandom_range(0, 1) == 1);
            if (wfull_ref && w_try && r_try) w_try = 1'b0;
            winc  <= w_try;
            rinc  <= r_try;
            wdata <= $urandom_range(0, 255);
        end
        @(posedge clk);
        winc <= 1'b0;
        rinc <= 1'b0;
        #4;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
