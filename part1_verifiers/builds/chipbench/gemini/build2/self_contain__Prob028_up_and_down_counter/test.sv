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

    logic       rst_n, mode;
    wire  [3:0] number_ref, number_dut;
    wire        zero_ref, zero_dut;

    RefModule good1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .mode   (mode),
        .number (number_ref),
        .zero   (zero_ref)
    );

    TopModule top_module1 (
        .clk    (clk),
        .rst_n  (rst_n),
        .mode   (mode),
        .number (number_dut),
        .zero   (zero_dut)
    );

    wire [4:0] ref_vec = {zero_ref, number_ref};
    wire [4:0] dut_vec = {zero_dut, number_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer seed;

    initial begin
        seed = 32'h2828_BCDE;
        rst_n = 1'b0; mode = 1'b1;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // 1. Count UP for 2.5 full decimal cycles (25 cycles)
        repeat (25) @(posedge clk);

        // 2. Switch to count DOWN for 2.5 full decimal cycles (25 cycles)
        mode <= 1'b0;
        repeat (25) @(posedge clk);

        // 3. Oscillate around 0 and 9
        @(posedge clk); mode <= 1'b1;
        repeat (3) @(posedge clk);
        mode <= 1'b0;
        repeat (5) @(posedge clk);
        mode <= 1'b1;
        repeat (3) @(posedge clk);

        // 4. Async reset mid-cycle while number != 0
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1; mode <= 1'b0; // immediately count down from 0 -> 9, zero rises on 1st edge!
        @(posedge clk); // zero is now 1, number is 9!
        // 5. Async reset right while zero == 1 and number == 9!
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1; mode <= 1'b1;

        // 6. Randomized mode toggling
        repeat (300) begin
            @(posedge clk);
            mode <= $random(seed);
        end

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
