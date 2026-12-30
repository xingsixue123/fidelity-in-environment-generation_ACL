`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [3:0] A_in;
    logic [3:0] B_in;
    logic C_1;
    wire [3:0] ref_S;
    wire [3:0] cand_S;
    wire  ref_CO;
    wire  cand_CO;

    RefModule reference (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(ref_S),
        .CO(ref_CO)
    );

    TopModule candidate (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(cand_S),
        .CO(cand_CO)
    );

    initial A_in = '0;
    initial B_in = '0;
    initial C_1 = '0;

    task automatic randomize_inputs(input integer step);
        begin
            A_in = $urandom % (2 ** (3 + 1));
            B_in = $urandom % (2 ** (3 + 1));
            C_1 = $urandom & 1;
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_S !== cand_S || ref_CO !== cand_CO) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_S !== cand_S || ref_CO !== cand_CO) errors = errors + 1;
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
