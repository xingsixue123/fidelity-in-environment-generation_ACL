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

    logic       rst_n, valid_in;
    logic [7:0] data_in;

    wire        valid_out_ref, valid_out_dut;
    wire [15:0] data_out_ref,  data_out_dut;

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

    wire [16:0] ref_vec = {valid_out_ref, data_out_ref};
    wire [16:0] dut_vec = {valid_out_dut, data_out_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer seed;

    initial begin
        seed = 32'h1010_5791;
        rst_n = 1'b0; valid_in = 1'b1; data_in = 8'hEE;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Back-to-back pairs
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h12;
        @(posedge clk); data_in <= 8'h34; // out: 0x1234
        @(posedge clk); data_in <= 8'hAB;
        @(posedge clk); data_in <= 8'hCD; // out: 0xABCD
        @(posedge clk); data_in <= 8'hFF;
        @(posedge clk); data_in <= 8'h00; // out: 0xFF00
        @(posedge clk); valid_in <= 1'b0; data_in <= 8'h77;
        repeat (3) @(posedge clk);

        // 2. Single byte then idle gaps, then second byte (verifies data_out holds previous value until pair completes)
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'h55;
        @(posedge clk); valid_in <= 1'b0; data_in <= 8'h99;
        @(posedge clk); valid_in <= 1'b0; data_in <= 8'h88;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hAA; // out: 0x55AA
        @(posedge clk); valid_in <= 1'b0;
        repeat (2) @(posedge clk);

        // 3. Async reset mid-pair (pending first byte must be discarded and outputs go 0 immediately)
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hDE;
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk); valid_in <= 1'b0;
        @(posedge clk); rst_n <= 1'b1;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hBE;
        @(posedge clk); valid_in <= 1'b1; data_in <= 8'hEF; // out: 0xBEEF

        // 4. Randomized stress
        repeat (300) begin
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
