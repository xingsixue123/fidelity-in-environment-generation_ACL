`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic       rst_n;
    wire  [3:0] gray_out_ref, gray_out_dut;

    RefModule good1 (
        .clk      (clk),
        .rst_n    (rst_n),
        .gray_out (gray_out_ref)
    );

    TopModule top_module1 (
        .clk      (clk),
        .rst_n    (rst_n),
        .gray_out (gray_out_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (gray_out_ref === (gray_out_ref ^ gray_out_dut ^ gray_out_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b | ref=%b dut=%b",
                             $time, rst_n, gray_out_ref, gray_out_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // Run > 2 full 32-cycle wraps (72 cycles)
        repeat (72) @(posedge clk);

        // Async reset at negedge clk mid-count (even phase, non-zero gray_out)
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Run 1 full wrap + odd number of cycles (37 cycles) to verify 2-cycle phase restart
        repeat (37) @(posedge clk);

        // Async reset at negedge clk on odd phase
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;

        // Run another full wrap (36 cycles)
        repeat (36) @(posedge clk);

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
