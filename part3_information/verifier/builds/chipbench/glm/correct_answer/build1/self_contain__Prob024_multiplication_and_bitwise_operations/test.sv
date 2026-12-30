`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [7:0] A;
    wire [15:0] ref_B;
    wire [15:0] cand_B;

    RefModule reference (
        .A(A),
        .B(ref_B)
    );

    TopModule candidate (
        .A(A),
        .B(cand_B)
    );

    initial A = '0;

    task automatic randomize_inputs(input integer step);
        begin
            A = $urandom % (2 ** (7 + 1));
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_B !== cand_B) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_B !== cand_B) errors = errors + 1;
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
