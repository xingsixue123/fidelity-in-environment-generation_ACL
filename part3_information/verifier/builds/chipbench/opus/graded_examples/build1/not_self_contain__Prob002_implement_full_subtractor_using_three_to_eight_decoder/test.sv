`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic A,
    output logic B,
    output logic Ci
);
    initial begin
        {A, B, Ci} <= 3'b000;
        // exhaustive, in order and reversed, twice
        repeat (2) begin
            for (int i = 0; i < 8; i++) @(posedge clk) {A, B, Ci} <= i[2:0];
            for (int i = 7; i >= 0; i--) @(posedge clk) {A, B, Ci} <= i[2:0];
        end
        // every ordered pair of input combinations (all single and multi-bit transitions)
        for (int i = 0; i < 8; i++)
            for (int j = 0; j < 8; j++) begin
                @(posedge clk) {A, B, Ci} <= i[2:0];
                @(posedge clk) {A, B, Ci} <= j[2:0];
            end
        // random, changing at both clock edges
        repeat (200) begin
            @(clk);
            {A, B, Ci} <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_D;
        int errortime_D;
        int errors_Co;
        int errortime_Co;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic A, B, Ci;
    logic D_ref, D_dut, Co_ref, Co_dut;

    stimulus_gen stim1 (.clk, .A, .B, .Ci);
    RefModule good1 (.A, .B, .Ci, .D(D_ref), .Co(Co_ref));
    TopModule top_module1 (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    wire tb_match = ( { D_ref, Co_ref } === ( { D_ref, Co_ref } ^ { D_dut, Co_dut } ^ { D_ref, Co_ref } ) );

    // Sample 1 time unit before every clock edge (both phases).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (D_ref !== (D_ref ^ D_dut ^ D_ref)) begin
            if (stats1.errors_D == 0) stats1.errortime_D = $time;
            stats1.errors_D++;
        end
        if (Co_ref !== (Co_ref ^ Co_dut ^ Co_ref)) begin
            if (stats1.errors_Co == 0) stats1.errortime_Co = $time;
            stats1.errors_Co++;
        end
        #1;
    end

    final begin
        if (stats1.errors_D) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "D", stats1.errors_D, stats1.errortime_D);
        else $display("Hint: Output '%s' has no mismatches.", "D");
        if (stats1.errors_Co) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Co", stats1.errors_Co, stats1.errortime_Co);
        else $display("Hint: Output '%s' has no mismatches.", "Co");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
