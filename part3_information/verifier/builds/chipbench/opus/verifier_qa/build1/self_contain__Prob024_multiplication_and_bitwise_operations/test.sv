`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_B = 0;
    int errortime_B = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0] A;
    logic [15:0] B_ref;
    logic [15:0] B_dut;

    RefModule good1 (
        .A(A),
        .B(B_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B_dut) );

    wire tb_match = (B_ref === (B_ref ^ B_dut ^ B_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(B_ref === (B_ref ^ B_dut ^ B_ref))) begin
            if (errors_B == 0) errortime_B = $time;
            errors_B++;
        end
    end

    initial begin
        A <= 8'd0;
        for (int i = 0; i < 256; i++) @(posedge clk) A <= i[7:0];
        repeat (200) @(posedge clk) A <= $urandom;
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_B) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "B", errors_B, errortime_B);
        else $display("Hint: Output '%s' has no mismatches.", "B");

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
