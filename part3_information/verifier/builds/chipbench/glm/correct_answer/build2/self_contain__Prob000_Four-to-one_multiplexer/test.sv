`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic [2-1:0] d0;
    logic [2-1:0] d1;
    logic [2-1:0] d2;
    logic [2-1:0] d3;
    logic [2-1:0] sel;
    logic [2-1:0] mux_out_ref, mux_out_dut;


    task drive_inputs;
        begin
            d0 = $urandom;
            d1 = $urandom;
            d2 = $urandom;
            d3 = $urandom;
            sel = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({mux_out_ref}) !== ({mux_out_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask





    RefModule reference (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref)
    );

    TopModule candidate (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        d0 = '0;
        d1 = '0;
        d2 = '0;
        d3 = '0;
        sel = '0;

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

