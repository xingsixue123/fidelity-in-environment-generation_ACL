`timescale 1ns/1ns
module tb;

    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    wire [7:0] out_c_ref;
    wire [7:0] out_c_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (out_c_ref !== out_c_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask



    RefModule ref_i (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref)
    );

    TopModule dut_i (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut)
    );

    initial begin
repeat (2000) begin {in_A,in_B,in_operation}=$urandom; #1 check(); end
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
