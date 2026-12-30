`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    logic       mode;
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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [4:0] ref_vec = {zero_ref, number_ref};
    wire [4:0] dut_vec = {zero_dut, number_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b mode=%b | ref=(num=%0d,zero=%b) dut=(num=%0d,zero=%b)",
                             $time, rst_n, mode, number_ref, zero_ref, number_dut, zero_dut);
                errors++;
            end
        end
    end

    integer i, seed;

    initial begin
        rst_n <= 1'b0;
        mode  <= 1'b1;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // Up count wrap: 0 -> 1..9 -> 0 -> 1 -> 2 (13 cycles)
        mode <= 1'b1;
        repeat (13) @(posedge clk);

        // Down count wrap: 3 -> 2 -> 1 -> 0 -> 9 -> 8..0 -> 9 -> 8 (15 cycles)
        mode <= 1'b0;
        repeat (15) @(posedge clk);

        // Mid-count mode flips around 0 and 9
        mode <= 1'b1;
        repeat (4) @(posedge clk);
        mode <= 1'b0;
        repeat (4) @(posedge clk);
        mode <= 1'b1;
        repeat (2) @(posedge clk);
        mode <= 1'b0;
        repeat (2) @(posedge clk);

        // Async reset at negedge clk while number != 0
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        mode  <= 1'b0; // Immediately count down 0 -> 9 (zero becomes 1 on this edge!)
        @(posedge clk);

        // Async reset at negedge clk while zero == 1 and number == 9!
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Randomized mode toggling with occasional async resets
        seed = 32'h2828_FEED;
        for (i = 0; i < 250; i = i + 1) begin
            @(posedge clk);
            mode <= $random(seed);
            if ((({$random(seed)} % 39) == 0)) begin
                @(negedge clk);
                rst_n <= 1'b0;
                @(posedge clk);
                rst_n <= 1'b1;
            end
        end

        @(posedge clk);
        #2 $finish;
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
