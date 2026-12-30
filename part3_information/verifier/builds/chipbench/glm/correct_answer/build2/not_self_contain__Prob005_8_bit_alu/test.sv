`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [8-1:0] in_A;
    logic [8-1:0] in_B;
    logic [2-1:0] in_operation;
    logic [8-1:0] out_c_ref, out_c_dut;


    task drive_inputs;
        begin
            in_A = $urandom;
            in_B = $urandom;
            in_operation = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({out_c_ref}) !== ({out_c_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref)
    );

    TopModule candidate (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        in_A = '0;
        in_B = '0;
        in_operation = '0;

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

