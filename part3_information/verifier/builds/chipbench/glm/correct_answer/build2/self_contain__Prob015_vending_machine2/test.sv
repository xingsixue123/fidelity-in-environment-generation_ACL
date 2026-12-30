`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg clk;
    reg rst;
    logic d1;
    logic d2;
    logic sel;
    logic out1_ref, out1_dut;
    logic out2_ref, out2_dut;
    logic out3_ref, out3_dut;
    initial begin clk = 1'b0; forever #5 clk = ~clk; end

    task drive_inputs;
        begin
            d1 = $urandom & 1'b1;
            d2 = $urandom & 1'b1;
            sel = $urandom & 1'b1;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({out1_ref, out2_ref, out3_ref}) !== ({out1_dut, out2_dut, out3_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk or negedge clk) take_sample;



    RefModule reference (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref)
    );

    TopModule candidate (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        d1 = 1'b0;
        d2 = 1'b0;
        sel = 1'b0;
        rst = 1'b0;
        repeat (5) @(posedge clk);
        rst = 1'b1;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                rst = 1'b0;
            end else begin
                rst = 1'b1;
            end
            @(negedge clk);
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

