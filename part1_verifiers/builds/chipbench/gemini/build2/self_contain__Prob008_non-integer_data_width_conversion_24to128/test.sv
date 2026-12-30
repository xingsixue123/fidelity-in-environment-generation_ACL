`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst_n, valid_in;
    logic [23:0] data_in;

    wire         valid_out_ref, valid_out_dut;
    wire [127:0] data_out_ref,  data_out_dut;

    RefModule good1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_ref),
        .data_out  (data_out_ref)
    );

    TopModule top_module1 (
        .clk       (clk),
        .rst_n     (rst_n),
        .valid_in  (valid_in),
        .data_in   (data_in),
        .valid_out (valid_out_dut),
        .data_out  (data_out_dut)
    );

    wire [128:0] ref_vec = {valid_out_ref, data_out_ref};
    wire [128:0] dut_vec = {valid_out_dut, data_out_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer i, seed;

    initial begin
        seed = 32'h0808_3579;
        rst_n = 1'b0; valid_in = 1'b0; data_in = 24'd0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Continuous 32 valid inputs (2 full 384-bit super-frames = 6 outputs) with distinct byte tags
        for (i = 0; i < 32; i = i + 1) begin
            @(posedge clk);
            valid_in <= 1'b1;
            data_in  <= {i[7:0], (8'hA0 + i[7:0]), (8'h50 + i[7:0])};
        end
        @(posedge clk); valid_in <= 1'b0; data_in <= 24'hDEADBE;
        repeat (4) @(posedge clk);

        // 2. Super-frame with valid_in=0 bubbles around cnt=5, 10, 15
        for (i = 0; i < 16; i = i + 1) begin
            @(posedge clk);
            valid_in <= 1'b1;
            data_in  <= $random(seed);
            if (i == 4 || i == 5 || i == 9 || i == 10 || i == 14 || i == 15) begin
                @(posedge clk);
                valid_in <= 1'b0;
                data_in  <= 24'hFFFFFF;
            end
        end
        @(posedge clk); valid_in <= 1'b0;
        repeat (3) @(posedge clk);

        // 3. Async reset mid-frame (after 7 valid inputs, while data_out is non-zero)
        for (i = 0; i < 7; i = i + 1) begin
            @(posedge clk);
            valid_in <= 1'b1;
            data_in  <= 24'h112233 + i;
        end
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk); valid_in <= 1'b0;
        @(posedge clk); rst_n <= 1'b1;

        // 4. Randomized stress
        repeat (250) begin
            @(posedge clk);
            valid_in <= (($unsigned($random(seed)) % 3) != 0);
            data_in  <= $random(seed);
        end

        @(posedge clk); valid_in <= 1'b0;
        repeat (3) @(posedge clk);
        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
