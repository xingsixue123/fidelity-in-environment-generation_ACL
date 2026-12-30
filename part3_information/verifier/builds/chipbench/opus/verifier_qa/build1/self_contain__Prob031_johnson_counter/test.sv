`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_Q = 0;
    int errortime_Q = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [3:0] Q_ref;
    logic [3:0] Q_dut;

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_dut) );

    wire tb_match = (Q_ref === (Q_ref ^ Q_dut ^ Q_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(Q_ref === (Q_ref ^ Q_dut ^ Q_ref))) begin
            if (errors_Q == 0) errortime_Q = $time;
            errors_Q++;
        end
    end

    initial begin
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        #2 rst_n = 1'b1;
        repeat (40) @(posedge clk);
        for (int i = 0; i < 8; i++) begin
            #3 rst_n = 1'b0;
            @(posedge clk);
            #3 rst_n = 1'b1;
            repeat (3 + 2 * i) @(posedge clk);
        end
        repeat (20) @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_Q) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", errors_Q, errortime_Q);
        else $display("Hint: Output '%s' has no mismatches.", "Q");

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
