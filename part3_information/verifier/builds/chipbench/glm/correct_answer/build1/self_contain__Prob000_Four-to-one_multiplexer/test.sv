`timescale 1ps/1ps
module tb ;
    localparam integer CYCLES = 1500;
    integer errors = 0;
    integer samples = 0;
    integer cycle;
    integer index;
    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    wire [1:0] ref_mux_out;
    wire [1:0] cand_mux_out;

    RefModule reference (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(ref_mux_out)
    );

    TopModule candidate (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(cand_mux_out)
    );

    initial d0 = '0;
    initial d1 = '0;
    initial d2 = '0;
    initial d3 = '0;
    initial sel = '0;

    task automatic randomize_inputs(input integer step);
        begin
            d0 = $urandom % (2 ** (1 + 1));
            d1 = $urandom % (2 ** (1 + 1));
            d2 = $urandom % (2 ** (1 + 1));
            d3 = $urandom % (2 ** (1 + 1));
            sel = $urandom % (2 ** (1 + 1));
        end
    endtask


    initial begin
        #49;
        samples = samples + 1;
        if (ref_mux_out !== cand_mux_out) errors = errors + 1;
        #1;
        for (cycle = 0; cycle < CYCLES; cycle = cycle + 1) begin
            #10;
            #1;
            randomize_inputs(cycle);
            #8;
            samples = samples + 1;
            if (ref_mux_out !== cand_mux_out) errors = errors + 1;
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
