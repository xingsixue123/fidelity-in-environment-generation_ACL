`timescale 1 ps/1 ps

module stimulus_gen (
    output logic A,
    output logic B,
    output logic Ci,
    input wire D,
    input wire Co
);
    initial begin
        integer k;
        for (k=0; k<8; k=k+1) begin {A,B,Ci} <= k; #2; end
        #2;
    end
endmodule

module tb;
     logic A;
     logic B;
     logic Ci;
     wire D_ref;
     wire D_dut;
     wire Co_ref;
     wire Co_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (D_ref === D_dut) && (Co_ref === Co_dut);
    stimulus_gen stim1 (
        .A(A),
        .B(B),
        .Ci(Ci)
    );

    RefModule good1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref)
    );

    TopModule top_module1 (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut)
    );

    always @(A or B or Ci) begin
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
