`timescale 1ns/1ns
module tb;

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0] Operation;
    wire [31:0] ALUResult_ref;
    wire [31:0] ALUResult_dut;

    integer samples = 0;
    integer errors = 0;
    time first_err = 0;

    task check;
        begin
            samples = samples + 1;
        if (ALUResult_ref !== ALUResult_dut) begin errors++; if (first_err==0) first_err=$time; end
        end
    endtask



    RefModule ref_i (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref)
    );

    TopModule dut_i (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut)
    );

    initial begin
repeat (4000) begin
        SrcA = $urandom;
        SrcB = $urandom;
        Operation = $urandom & 15;
        if (Operation == 4'hb) Operation = 4'ha;
        #1 check();
    end
    SrcA = 32'h80000000; SrcB = 32'h00000000; Operation = 4'h7; #1 check();
    SrcA = 32'h7fffffff; SrcB = 32'h00000001; Operation = 4'h2; #1 check();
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
