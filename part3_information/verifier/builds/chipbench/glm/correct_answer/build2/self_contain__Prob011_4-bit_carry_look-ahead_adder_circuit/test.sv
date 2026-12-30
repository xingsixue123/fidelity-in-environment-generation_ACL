`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [4-1:0] A_in;
    logic [4-1:0] B_in;
    logic C_1;
    logic [4-1:0] S_ref, S_dut;
    logic CO_ref, CO_dut;


    task drive_inputs;
        begin
            A_in = $urandom;
            B_in = $urandom;
            C_1 = $urandom & 1'b1;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({S_ref, CO_ref}) !== ({S_dut, CO_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref)
    );

    TopModule candidate (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        A_in = '0;
        B_in = '0;
        C_1 = 1'b0;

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

