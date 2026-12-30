`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [32-1:0] SrcA;
    logic [32-1:0] SrcB;
    logic [4-1:0] Operation;
    logic [32-1:0] ALUResult_ref, ALUResult_dut;


    task drive_inputs;
        begin
            SrcA = $urandom;
            SrcB = $urandom;
            Operation = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({ALUResult_ref}) !== ({ALUResult_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_ref)
    );

    TopModule candidate (
        .SrcA(SrcA),
        .SrcB(SrcB),
        .Operation(Operation),
        .ALUResult(ALUResult_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        SrcA = '0;
        SrcB = '0;
        Operation = '0;

        repeat (5000) begin

            drive_inputs;
            #1;
            take_sample;
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

