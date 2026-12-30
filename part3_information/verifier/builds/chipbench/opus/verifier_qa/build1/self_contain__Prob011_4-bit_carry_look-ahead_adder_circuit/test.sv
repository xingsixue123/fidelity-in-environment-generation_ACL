`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_S = 0;
    int errortime_S = 0;
    int errors_CO = 0;
    int errortime_CO = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    logic [3:0] S_ref;
    logic [3:0] S_dut;
    logic CO_ref;
    logic CO_dut;

    RefModule good1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref) );

    TopModule top_module1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut) );

    wire tb_match = (S_ref === (S_ref ^ S_dut ^ S_ref)) && (CO_ref === (CO_ref ^ CO_dut ^ CO_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(S_ref === (S_ref ^ S_dut ^ S_ref))) begin
            if (errors_S == 0) errortime_S = $time;
            errors_S++;
        end
        if (!(CO_ref === (CO_ref ^ CO_dut ^ CO_ref))) begin
            if (errors_CO == 0) errortime_CO = $time;
            errors_CO++;
        end
    end

    initial begin
        A_in <= 4'd0; B_in <= 4'd0; C_1 <= 1'b0;
        for (int i = 0; i < 512; i++) @(posedge clk) {C_1, A_in, B_in} <= i[8:0];
        repeat (300) @(posedge clk) {C_1, A_in, B_in} <= 9'($urandom);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_S) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "S", errors_S, errortime_S);
        else $display("Hint: Output '%s' has no mismatches.", "S");
        if (errors_CO) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "CO", errors_CO, errortime_CO);
        else $display("Hint: Output '%s' has no mismatches.", "CO");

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
