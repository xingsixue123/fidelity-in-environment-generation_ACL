`timescale 1ns/1ns
module tb;

    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    wire [3:0] S_ref;
    wire [3:0] S_dut;
    wire CO_ref;
    wire CO_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (S_ref !== S_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (CO_ref !== CO_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask



    RefModule ref_i (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref)
    );

    TopModule dut_i (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut)
    );

    initial begin
repeat (600) begin {A_in,B_in,C_1}=$urandom; #1 check(); end
        $display("Mismatches: %0d in %0d samples", errors, samples);
        if (errors) $display("First mismatch at %0t", first_err);
        $finish;
    end

    initial begin
        #100000;
        $display("TIMEOUT");
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end
endmodule
