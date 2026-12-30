`timescale 1 ps/1 ps

module stimulus_gen (
    output logic [1:0] d0,
    output logic [1:0] d1,
    output logic [1:0] d2,
    output logic [1:0] d3,
    output logic [1:0] sel,
    input wire [1:0] mux_out
);
    initial begin
        integer k;
        for (k=0; k<1024; k=k+1) begin {d3,d2,d1,d0,sel} <= k; #2; end
        #2;
    end
endmodule

module tb;
     logic [1:0] d0;
     logic [1:0] d1;
     logic [1:0] d2;
     logic [1:0] d3;
     logic [1:0] sel;
     wire [1:0] mux_out_ref;
     wire [1:0] mux_out_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (mux_out_ref === mux_out_dut);
    stimulus_gen stim1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel)
    );

    RefModule good1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_ref)
    );

    TopModule top_module1 (
        .d0(d0),
        .d1(d1),
        .d2(d2),
        .d3(d3),
        .sel(sel),
        .mux_out(mux_out_dut)
    );

    always @(d0 or d1 or d2 or d3 or sel) begin
        #1;
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #700000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
