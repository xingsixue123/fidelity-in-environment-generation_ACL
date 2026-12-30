`timescale 1ps/1ps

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

module tb;
    reg        clk;
    reg        rst_n;
    reg        winc;
    reg        rinc;
    reg  [7:0] wdata;

    wire       wfull_ref;
    wire       rempty_ref;
    wire [7:0] rdata_ref;

    wire       wfull_dut;
    wire       rempty_dut;
    wire [7:0] rdata_dut;

    integer total_samples;
    integer mismatches;
    integer i;
    reg [31:0] lfsr;
    reg [7:0]  seq;
    reg        next_w;
    reg        next_r;

    RefModule u_ref (
        .clk    (clk),
        .rst_n  (rst_n),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_ref),
        .rempty (rempty_ref),
        .rdata  (rdata_ref)
    );

    TopModule u_dut (
        .clk    (clk),
        .rst_n  (rst_n),
        .winc   (winc),
        .rinc   (rinc),
        .wdata  (wdata),
        .wfull  (wfull_dut),
        .rempty (rempty_dut),
        .rdata  (rdata_dut)
    );

    initial begin
        clk = 1'b0;
        forever #5 clk = ~clk;
    end

    initial begin
        #500000;
        $display("TIMEOUT");
        $finish;
    end

    task automatic check;
        reg err;
        begin
            total_samples = total_samples + 1;
            err = 1'b0;
            if (wfull_ref  !== (wfull_ref  ^ wfull_dut  ^ wfull_ref))  err = 1'b1;
            if (rempty_ref !== (rempty_ref ^ rempty_dut ^ rempty_ref)) err = 1'b1;
            if (rdata_ref  !== (rdata_ref  ^ rdata_dut  ^ rdata_ref))  err = 1'b1;
            if (err) begin
                if (mismatches < 25)
                    $display("Mismatch at %0t: rst_n=%b winc=%b rinc=%b wdata=%h | ref={full=%b empty=%b rdata=%h} dut={full=%b empty=%b rdata=%h}",
                             $time, rst_n, winc, rinc, wdata,
                             wfull_ref, rempty_ref, rdata_ref,
                             wfull_dut, rempty_dut, rdata_dut);
                mismatches = mismatches + 1;
            end
        end
    endtask

    task automatic step(input vw, input vr, input [7:0] vd);
        begin
            @(negedge clk);
            winc  = vw;
            rinc  = vr;
            wdata = vd;
            @(posedge clk);
            #1;
            check();
        end
    endtask

    function [31:0] next_lfsr(input [31:0] s);
        begin
            next_lfsr = {s[30:0], s[31] ^ s[21] ^ s[1] ^ s[0]};
        end
    endfunction

    initial begin
        total_samples = 0;
        mismatches    = 0;
        lfsr          = 32'h51A7_F00D;
        seq           = 8'h00;

        // Sync-safe reset: hold rst_n=0 across clock edges, only check after posedge clk
        rst_n = 1'b0;
        winc  = 1'b0;
        rinc  = 1'b0;
        wdata = 8'h00;

        repeat (3) begin
            @(posedge clk);
            #1;
            check();
        end

        @(negedge clk);
        rst_n = 1'b1;
        @(posedge clk);
        #1;
        check();

        // Phase 1: Fill to full (16 writes) + 4 overflow attempts
        for (i = 0; i < 16; i = i + 1) begin
            step(1'b1, 1'b0, 8'h10 + i[7:0]);
        end
        for (i = 0; i < 4; i = i + 1) begin
            step(1'b1, 1'b0, 8'hE0 + i[7:0]);
        end

        // Phase 2: Drain to empty (16 reads) + 4 underflow attempts
        for (i = 0; i < 16; i = i + 1) begin
            step(1'b0, 1'b1, 8'h00);
        end
        for (i = 0; i < 4; i = i + 1) begin
            step(1'b0, 1'b1, 8'h00);
        end

        // Phase 3: Simultaneous winc=1 & rinc=1 at occupancy = 1 across wrap-around (24 cycles)
        step(1'b1, 1'b0, 8'hA0); // occ = 1
        for (i = 0; i < 24; i = i + 1) begin
            step(1'b1, 1'b1, 8'hA1 + i[7:0]);
        end
        step(1'b0, 1'b1, 8'h00); // drain last 1 -> empty

        // Phase 4: Simultaneous winc=1 & rinc=1 at occupancy = 8 and 15 across wrap-around
        for (i = 0; i < 8; i = i + 1) begin
            step(1'b1, 1'b0, 8'h30 + i[7:0]); // occ = 8
        end
        for (i = 0; i < 20; i = i + 1) begin
            step(1'b1, 1'b1, 8'h40 + i[7:0]);
        end
        for (i = 0; i < 7; i = i + 1) begin
            step(1'b1, 1'b0, 8'h60 + i[7:0]); // occ = 15
        end
        for (i = 0; i < 20; i = i + 1) begin
            step(1'b1, 1'b1, 8'h70 + i[7:0]);
        end
        // Write 1 more -> full at non-zero pointer offset, then attempt overflow, then drain
        step(1'b1, 1'b0, 8'hFE);
        step(1'b1, 1'b0, 8'hFF);
        for (i = 0; i < 18; i = i + 1) begin
            step(1'b0, 1'b1, 8'h00);
        end

        // Phase 5: Randomized stress avoiding simultaneous winc=1 & rinc=1 on full/empty boundaries
        for (i = 0; i < 400; i = i + 1) begin
            lfsr   = next_lfsr(lfsr);
            next_w = lfsr[0];
            next_r = lfsr[1];
            // Bias slightly to explore both full and empty states thoroughly
            if ((i % 60) < 25)
                next_w = lfsr[0] | lfsr[2];
            else if ((i % 60) < 50)
                next_r = lfsr[1] | lfsr[3];

            if (wfull_ref && next_w && next_r) begin
                if (lfsr[4]) next_r = 1'b0;
                else         next_w = 1'b0;
            end
            if (rempty_ref && next_w && next_r) begin
                if (lfsr[5]) next_w = 1'b0;
                else         next_r = 1'b0;
            end
            seq = seq + 8'd1;
            step(next_w, next_r, seq ^ lfsr[15:8]);
        end

        // Phase 6: Mid-operation sync-safe reset + post-reset write/read verification
        for (i = 0; i < 5; i = i + 1) begin
            if (!wfull_ref)
                step(1'b1, 1'b0, 8'hB0 + i[7:0]);
        end

        @(negedge clk);
        rst_n = 1'b0;
        winc  = 1'b0;
        rinc  = 1'b0;
        repeat (2) begin
            @(posedge clk);
            #1;
            check();
        end

        @(negedge clk);
        rst_n = 1'b1;
        for (i = 0; i < 8; i = i + 1) begin
            step(1'b1, 1'b0, 8'hC0 + i[7:0]);
        end
        for (i = 0; i < 10; i = i + 1) begin
            step(1'b0, 1'b1, 8'h00);
        end

        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", mismatches, total_samples);
    end
endmodule
