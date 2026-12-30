`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [3:0] gray_out_ref, gray_out_dut;

    always #5 clk = ~clk;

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

    wire tb_match = (gray_out_ref === (gray_out_ref ^ gray_out_dut ^ gray_out_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b ref=%b dut=%b", $time, rst_n, gray_out_ref, gray_out_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n = 1'b1;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // Run 3 full 16-state cycles (3 * 32 = 96 clocks)
        repeat (96) @(posedge clk);

        // Mid-count async reset (when gray_out != 0000)
        repeat (11) @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Run 2 more full cycles (64 clocks)
        repeat (64) @(posedge clk);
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
