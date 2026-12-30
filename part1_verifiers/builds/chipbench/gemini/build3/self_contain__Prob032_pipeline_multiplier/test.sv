`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    logic [3:0] mul_a;
    logic [3:0] mul_b;
    wire  [7:0] mul_out_ref, mul_out_dut;

    RefModule good1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .mul_a   (mul_a),
        .mul_b   (mul_b),
        .mul_out (mul_out_ref)
    );

    TopModule top_module1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .mul_a   (mul_a),
        .mul_b   (mul_b),
        .mul_out (mul_out_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (mul_out_ref === (mul_out_ref ^ mul_out_dut ^ mul_out_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b a=%0d b=%0d | ref=%0d dut=%0d",
                             $time, rst_n, mul_a, mul_b, mul_out_ref, mul_out_dut);
                errors++;
            end
        end
    end

    integer a, b, i, seed;

    initial begin
        rst_n <= 1'b0;
        mul_a <= 4'hF;
        mul_b <= 4'hF;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // First edge after reset must still output 0; second edge outputs 15*15=225
        @(posedge clk);
        mul_a <= 4'hA;
        mul_b <= 4'h5;
        @(posedge clk);

        // Stream all 256 (mul_a, mul_b) pairs back-to-back (1 per cycle)
        for (a = 0; a < 16; a = a + 1) begin
            for (b = 0; b < 16; b = b + 1) begin
                mul_a <= a[3:0];
                mul_b <= b[3:0];
                @(posedge clk);
            end
        end

        // Flush pipeline (2 cycles)
        mul_a <= 4'd0;
        mul_b <= 4'd0;
        repeat (3) @(posedge clk);

        // Fill pipeline with non-zero values, then async reset at negedge clk
        mul_a <= 4'hF;
        mul_b <= 4'hE;
        @(posedge clk);
        mul_a <= 4'hD;
        mul_b <= 4'hC;
        @(posedge clk);
        mul_a <= 4'hB;
        mul_b <= 4'h9;
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Verify stage 1 was also cleared (1st edge after release must stay 0)
        repeat (4) @(posedge clk);

        // Randomized streaming with occasional async resets
        seed = 32'h3232_9876;
        for (i = 0; i < 80; i = i + 1) begin
            mul_a <= $random(seed);
            mul_b <= $random(seed);
            @(posedge clk);
            if ((({$random(seed)} % 29) == 0)) begin
                @(negedge clk);
                rst_n <= 1'b0;
                @(posedge clk);
                rst_n <= 1'b1;
            end
        end

        repeat (3) @(posedge clk);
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
