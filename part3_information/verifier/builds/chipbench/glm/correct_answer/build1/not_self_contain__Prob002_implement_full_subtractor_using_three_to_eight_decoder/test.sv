`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic A;
    logic B;
    logic Ci;
    wire  ref_D;
    wire  cand_D;
    wire  ref_Co;
    wire  cand_Co;

    RefModule reference (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(ref_D),
        .Co(ref_Co)
    );

    TopModule candidate (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(cand_D),
        .Co(cand_Co)
    );

    initial A = '0;
    initial B = '0;
    initial Ci = '0;

    task automatic randomize_inputs(input integer step);
        begin
            A = $urandom & 1;
            B = $urandom & 1;
            Ci = $urandom & 1;
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_D !== cand_D || ref_Co !== cand_Co) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_D !== cand_D || ref_Co !== cand_Co) errors = errors + 1;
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
