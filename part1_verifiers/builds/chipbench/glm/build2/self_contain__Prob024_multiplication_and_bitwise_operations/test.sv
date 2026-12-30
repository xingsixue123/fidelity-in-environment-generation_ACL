`timescale 1ns/1ns
module tb;

    logic [7:0] A;
    wire [15:0] B_ref;
    wire [15:0] B_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (B_ref !== B_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask



    RefModule ref_i (
        .A(A),
        .B(B_ref)
    );

    TopModule dut_i (
        .A(A),
        .B(B_dut)
    );

    initial begin
repeat (600) begin A=$urandom; #1 check(); end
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
