`timescale 1 ps/1 ps

// Combinational 4:1 mux: the example from the prompt (d0..d3 = 11,10,01,00, sel 00..11),
// then all 1024 input combinations, then random.
module tb();
    logic [1:0] d0;
    logic [1:0] d1;
    logic [1:0] d2;
    logic [1:0] d3;
    logic [1:0] sel;
    wire [1:0] mux_out_ref, mux_out_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
    TopModule top_module1 (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_mux_out = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_mux_out && mux_out_ref !== 'x && mux_out_ref !== mux_out_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    initial begin : stimulus
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 0;
        @(negedge clk); chk_en = 1;
        for (int s = 0; s < 4; s++) begin sel = s; @(negedge clk); end
        for (int k = 0; k < 1024; k++) begin {d0, d1, d2, d3, sel} = k[9:0]; @(negedge clk); end
        repeat (500) begin {d0, d1, d2, d3, sel} = $urandom; @(negedge clk); end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mux_out", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "mux_out");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
