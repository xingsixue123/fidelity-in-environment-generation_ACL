`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_D = 0;
    int errortime_D = 0;
    int errors_Co = 0;
    int errortime_Co = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic A;
    logic B;
    logic Ci;
    logic D_ref;
    logic D_dut;
    logic Co_ref;
    logic Co_dut;

    RefModule good1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref) );

    TopModule top_module1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut) );

    wire tb_match = (D_ref === (D_ref ^ D_dut ^ D_ref)) && (Co_ref === (Co_ref ^ Co_dut ^ Co_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(D_ref === (D_ref ^ D_dut ^ D_ref))) begin
            if (errors_D == 0) errortime_D = $time;
            errors_D++;
        end
        if (!(Co_ref === (Co_ref ^ Co_dut ^ Co_ref))) begin
            if (errors_Co == 0) errortime_Co = $time;
            errors_Co++;
        end
    end

    initial begin
        {A, B, Ci} <= 3'b000;
        for (int r = 0; r < 4; r++)
            for (int i = 0; i < 8; i++) @(posedge clk) {A, B, Ci} <= i[2:0];
        repeat (200) @(posedge clk) {A, B, Ci} <= 3'($urandom);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", errors_D, errortime_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (errors_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", errors_Co, errortime_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");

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
