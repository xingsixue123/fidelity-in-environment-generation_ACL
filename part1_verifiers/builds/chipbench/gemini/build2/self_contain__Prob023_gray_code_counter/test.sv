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

    wire tb_match = (gray_out_ref === (gray_out_ref ^ gray_out_dut ^ gray_out_ref));

    initial begin
        rst_n = 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // Run through 3 full 16-state cycles (3 * 32 = 96 cycles)
        repeat (96) @(posedge clk);

        // Async reset mid-cycle on odd step (gray_out != 0)
        repeat (11) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0; // gray_out MUST drop to 0000 asynchronously!
        @(posedge clk);
        rst_n <= 1'b1;

        // Verify full cycle after reset
        repeat (36) @(posedge clk);

        // Async reset mid-cycle on even step (gray_out != 0)
        repeat (14) @(posedge clk);
        @(negedge clk);
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        repeat (40) @(posedge clk);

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
