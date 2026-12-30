`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [2-1:0] ALUOp;
    logic [7-1:0] Funct7;
    logic [3-1:0] Funct3;
    logic [4-1:0] Operation_ref, Operation_dut;


    task drive_inputs;
        begin
            ALUOp = $urandom;
            Funct7 = $urandom;
            Funct3 = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({Operation_ref}) !== ({Operation_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_ref)
    );

    TopModule candidate (
        .ALUOp(ALUOp),
        .Funct7(Funct7),
        .Funct3(Funct3),
        .Operation(Operation_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        ALUOp = '0;
        Funct7 = '0;
        Funct3 = '0;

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

