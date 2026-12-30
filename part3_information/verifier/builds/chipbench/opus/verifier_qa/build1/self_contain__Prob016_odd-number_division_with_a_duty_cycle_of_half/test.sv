`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_clk_out7 = 0;
    int errortime_clk_out7 = 0;

    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    logic clk_out7_ref;
    logic clk_out7_dut;

    RefModule good1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_ref) );

    TopModule top_module1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_dut) );

    wire tb_match = (clk_out7_ref === (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref));

    always @(posedge clk_in, negedge clk_in) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(clk_out7_ref === (clk_out7_ref ^ clk_out7_dut ^ clk_out7_ref))) begin
            if (errors_clk_out7 == 0) errortime_clk_out7 = $time;
            errors_clk_out7++;
        end
    end

    initial begin
        rst <= 1'b0;
        repeat (2) @(posedge clk_in);
        #2 rst = 1'b1;
        repeat (100) @(posedge clk_in);
        for (int i = 0; i < 7; i++) begin
            #(2 + 5 * (i % 2)) rst = 1'b0;     // assert in either half of the clock period
            repeat (2) @(posedge clk_in);
            #2 rst = 1'b1;
            repeat (20 + 3 * i) @(posedge clk_in);
        end
        repeat (50) @(posedge clk_in);
        #1 $finish;
    end

    final begin
        if (errors_clk_out7) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out7", errors_clk_out7, errortime_clk_out7);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out7");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
