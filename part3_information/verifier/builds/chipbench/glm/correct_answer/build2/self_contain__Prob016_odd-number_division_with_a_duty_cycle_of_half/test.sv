`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg clk_in;
    reg rst;
    logic clk_out7_ref, clk_out7_dut;
    initial begin clk_in = 1'b0; forever #5 clk_in = ~clk_in; end

    task drive_inputs;
        begin

        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({clk_out7_ref}) !== ({clk_out7_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk_in or negedge clk_in) take_sample;



    RefModule reference (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_ref)
    );

    TopModule candidate (
        .clk_in(clk_in),
        .rst(rst),
        .clk_out7(clk_out7_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;

        rst = 1'b1;
        repeat (5) @(posedge clk_in);
        rst = 1'b0;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                rst = 1'b1;
            end else begin
                rst = 1'b0;
            end
            @(negedge clk_in);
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

