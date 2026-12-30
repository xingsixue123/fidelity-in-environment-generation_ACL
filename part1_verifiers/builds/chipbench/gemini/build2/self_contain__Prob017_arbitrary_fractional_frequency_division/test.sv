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

    logic rst;
    wire  clk_out_ref, clk_out_dut;

    RefModule good1 (
        .clk_in  (clk_in),
        .rst     (rst),
        .clk_out (clk_out_ref)
    );

    TopModule top_module1 (
        .clk_in  (clk_in),
        .rst     (rst),
        .clk_out (clk_out_dut)
    );

    wire tb_match = (clk_out_ref === (clk_out_ref ^ clk_out_dut ^ clk_out_ref));

    initial begin
        rst = 1'b0;
        repeat (2) @(posedge clk_in);
        rst <= 1'b1;

        // Run 3 full 87-cycle super-periods (261 cycles)
        repeat (261) @(posedge clk_in);

        // Mid-super-period reset (synchronous-safe before posedge, during div_flag==1 and clk_out==1)
        repeat (26) @(posedge clk_in);
        @(negedge clk_in); #3;
        rst = 1'b0;
        repeat (2) @(posedge clk_in);
        rst <= 1'b1;

        // Run 2 more full 87-cycle super-periods
        repeat (174) @(posedge clk_in);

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
