`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg clk_fast;
    reg clk_slow;
    reg rst_n;
    logic data_in;
    logic data_out_ref, data_out_dut;
    initial begin clk_fast = 1'b0; forever #2 clk_fast = ~clk_fast; end
    initial begin clk_slow = 1'b0; forever #20 clk_slow = ~clk_slow; end

    task drive_inputs;
        begin
            data_in = $urandom & 1'b1;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({data_out_ref}) !== ({data_out_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk_fast or negedge clk_fast) take_sample;
    always @(posedge clk_slow or negedge clk_slow) take_sample;



    RefModule reference (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_ref)
    );

    TopModule candidate (
        .clk_fast(clk_fast),
        .clk_slow(clk_slow),
        .rst_n(rst_n),
        .data_in(data_in),
        .data_out(data_out_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        data_in = 1'b0;
        rst_n = 1'b0;
        repeat (5) @(posedge clk_fast);
        rst_n = 1'b1;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                rst_n = 1'b0;
            end else begin
                rst_n = 1'b1;
            end
            @(negedge clk_fast);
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

