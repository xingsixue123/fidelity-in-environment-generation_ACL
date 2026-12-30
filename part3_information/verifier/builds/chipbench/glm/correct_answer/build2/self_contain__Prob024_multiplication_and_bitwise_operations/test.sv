`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [8-1:0] A;
    logic [16-1:0] B_ref, B_dut;


    task drive_inputs;
        begin
            A = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({B_ref}) !== ({B_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .A(A),
        .B(B_ref)
    );

    TopModule candidate (
        .A(A),
        .B(B_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        A = '0;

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

