`timescale 1ns/1ns
module tb;

    logic A;
    logic B;
    logic Ci;
    wire D_ref;
    wire D_dut;
    wire Co_ref;
    wire Co_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (D_ref !== D_dut) begin errors++; if (first_err==0) first_err=$time; end
        if (Co_ref !== Co_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask



    RefModule ref_i (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref)
    );

    TopModule dut_i (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut)
    );

    initial begin
repeat (16) begin
        {A,B,Ci} = samples & 7; #1 check(); samples=samples+1;
    end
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
