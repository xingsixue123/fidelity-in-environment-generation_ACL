`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst, mask_check;
    wire  clk_out7_ref, clk_out7_dut;

    RefModule good1 (
        .clk_in   (clk_in),
        .rst      (rst),
        .clk_out7 (clk_out7_ref)
    );

    TopModule top_module1 (
        .clk_in   (clk_in),
        .rst      (rst),
        .clk_out7 (clk_out7_dut)
    );

    wire tb_match = mask_check ? 1'b1 : (clk_out7_ref === (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref));

    initial begin
        rst = 1'b0; mask_check = 1'b1;
        repeat (2) @(posedge clk_in);
        @(negedge clk_in);
        mask_check <= 1'b0;
        @(posedge clk_in);
        rst <= 1'b1;

        // Observe 10 full output periods (70 input clock cycles)
        repeat (70) @(posedge clk_in);

        // Mid-run reset during high phase (mask the 1 half-cycle until both posedge and negedge sample rst==0)
        repeat (5) @(posedge clk_in);
        @(negedge clk_in); #3;
        mask_check = 1'b1;
        rst = 1'b0;
        @(posedge clk_in);
        @(negedge clk_in);
        mask_check <= 1'b0;
        @(posedge clk_in);
        rst <= 1'b1;

        // Observe 10 more full output periods
        repeat (70) @(posedge clk_in);

        @(negedge clk_in);
        #2 $finish;
    end

    always @(posedge clk_in, negedge clk_in) begin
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
