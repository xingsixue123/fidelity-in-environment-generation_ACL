`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic A;
    logic B;
    logic Ci;
    logic D_ref, D_dut;
    logic Co_ref, Co_dut;


    task drive_inputs;
        begin
            A = $urandom & 1'b1;
            B = $urandom & 1'b1;
            Ci = $urandom & 1'b1;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({D_ref, Co_ref}) !== ({D_dut, Co_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref)
    );

    TopModule candidate (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        A = 1'b0;
        B = 1'b0;
        Ci = 1'b0;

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

