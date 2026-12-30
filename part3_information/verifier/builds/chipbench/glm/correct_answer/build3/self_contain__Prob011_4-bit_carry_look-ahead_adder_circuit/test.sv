`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [3:0] A_in,
    output logic [3:0] B_in,
    output logic C_1,
    input wire [3:0] S,
    input wire CO
);
    initial begin
        integer k;
        for (k=0; k<512; k=k+1) begin {A_in,B_in,C_1} <= k; #2; end
        #2;
    end
endmodule

module tb;
     logic [3:0] A_in;
     logic [3:0] B_in;
     logic C_1;
     wire [3:0] S_ref;
     wire [3:0] S_dut;
     wire CO_ref;
     wire CO_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (S_ref === S_dut) && (CO_ref === CO_dut);
    stimulus_gen stim1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1)
    );

    RefModule good1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref)
    );

    TopModule top_module1 (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut)
    );

    always @(A_in or B_in or C_1) begin
        #1;
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
