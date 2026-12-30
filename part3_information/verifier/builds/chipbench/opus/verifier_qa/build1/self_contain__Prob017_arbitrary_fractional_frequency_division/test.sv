`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_clk_out = 0;
    int errortime_clk_out = 0;

    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    logic clk_out_ref;
    logic clk_out_dut;

    RefModule good1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out(clk_out_ref) );

    TopModule top_module1 (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out(clk_out_dut) );

    wire tb_match = (clk_out_ref === (clk_out_ref ^ clk_out_dut ^ clk_out_ref));

    always @(posedge clk_in, negedge clk_in) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(clk_out_ref === (clk_out_ref ^ clk_out_dut ^ clk_out_ref))) begin
            if (errors_clk_out == 0) errortime_clk_out = $time;
            errors_clk_out++;
        end
    end

    initial begin
        rst <= 1'b0;
        repeat (2) @(posedge clk_in);
        #2 rst = 1'b1;
        repeat (87 * 6 + 10) @(posedge clk_in);
        #3 rst = 1'b0;
        repeat (2) @(posedge clk_in);
        #2 rst = 1'b1;
        repeat (130) @(posedge clk_in);
        #7 rst = 1'b0;
        @(posedge clk_in);
        #2 rst = 1'b1;
        repeat (87 * 3) @(posedge clk_in);
        #1 $finish;
    end

    final begin
        if (errors_clk_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clk_out", errors_clk_out, errortime_clk_out);
        else $display("Hint: Output '%s' has no mismatches.", "clk_out");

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
