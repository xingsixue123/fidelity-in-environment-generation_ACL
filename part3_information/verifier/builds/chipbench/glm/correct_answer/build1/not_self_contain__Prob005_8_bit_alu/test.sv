`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [7:0] in_A;
    logic [7:0] in_B;
    logic [1:0] in_operation;
    wire [7:0] ref_out_c;
    wire [7:0] cand_out_c;

    RefModule reference (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(ref_out_c)
    );

    TopModule candidate (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(cand_out_c)
    );

    initial in_A = '0;
    initial in_B = '0;
    initial in_operation = '0;

    task automatic randomize_inputs(input integer step);
        begin
            in_A = $urandom % (2 ** (7 + 1));
            in_B = $urandom % (2 ** (7 + 1));
            in_operation = $urandom % (2 ** (1 + 1));
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_out_c !== cand_out_c) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_out_c !== cand_out_c) errors = errors + 1;
        end
        #20;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
