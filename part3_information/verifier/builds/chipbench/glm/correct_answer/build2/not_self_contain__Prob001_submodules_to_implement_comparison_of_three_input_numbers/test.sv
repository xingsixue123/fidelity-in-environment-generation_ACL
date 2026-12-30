`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    reg clk;
    reg rst_n;
    logic [8-1:0] a;
    logic [8-1:0] b;
    logic [8-1:0] c;
    logic [8-1:0] d_ref, d_dut;
    initial begin clk = 1'b0; forever #5 clk = ~clk; end

    task drive_inputs;
        begin
            a = $urandom;
            b = $urandom;
            c = $urandom;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({d_ref}) !== ({d_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk or negedge clk) take_sample;



    RefModule reference (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref)
    );

    TopModule candidate (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        a = '0;
        b = '0;
        c = '0;
        rst_n = 1'b0;
        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                rst_n = 1'b0;
            end else begin
                rst_n = 1'b1;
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

