`timescale 1ns/1ps
// Combinational 4:1 mux: exhaustive over d0..d3 x sel (1024 combos), compared 1 ns after every input change,
// plus twice per clock period by the free-running sampling clock (clk is not connected to the designs).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg [1:0] d0, d1, d2, d3, sel;
    wire [1:0] y_ref, y_dut;

    RefModule ref_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_ref));
    TopModule dut_i (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(y_dut));

    integer errors = 0, samples = 0;
    reg started = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (y_ref !== y_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d in=%b_%b_%b_%b sel=%b ref=%b dut=%b",
                                          $time, tag, d0, d1, d2, d3, sel, y_ref, y_dut);
            end
        end
    endtask

    // sampling process: twice per clock period (inputs are always defined once 'started' is set)
    always @(posedge clk) if (started) begin
        #4 check(1);
        #5 check(2);
    end

    // apply a new input vector (never exactly on a clock edge), compare after it settled
    task automatic apply(input [9:0] v);
        begin
            if ($time % 5 == 0) #1;
            {d0, d1, d2, d3, sel} = v;
            started = 1;
            #1 check(10);
        end
    endtask
    // same, but hold longer so that the clock sampler sees it, with an extra late compare
    task automatic apply_slow(input [9:0] v);
        begin
            @(posedge clk); #1;
            {d0, d1, d2, d3, sel} = v;
            started = 1;
            #1 check(11);
            #2 check(12);
        end
    endtask

    integer i, j, k;
    reg [9:0] cur, nxt;
    initial begin
        {d0, d1, d2, d3, sel} = 10'b0;
        // directed: the "given values" of the prompt, sel sweeping 0..3 (outputs 11,10,01,00)
        for (i = 0; i < 4; i = i + 1) begin
            @(posedge clk); #1;
            d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = i[1:0];
            started = 1;
            #1 check(13); #2 check(14);
        end
        // exhaustive, one combination per clock period with several compare points
        for (i = 0; i < 1024; i = i + 1) apply_slow(i[9:0]);
        // exhaustive, fast: ascending, descending
        for (i = 0; i < 1024; i = i + 1) apply(i[9:0]);
        for (i = 1023; i >= 0; i = i - 1) apply(i[9:0]);
        // all single-bit transitions from every state
        for (i = 0; i < 1024; i = i + 1)
            for (j = 0; j < 10; j = j + 1) begin
                apply(i[9:0]);
                apply(i[9:0] ^ (10'b1 << j));
            end
        // every select with every one-hot-ish data pattern: each data input unique value, sel varied while data fixed
        for (i = 0; i < 256; i = i + 1)
            for (j = 0; j < 4; j = j + 1) apply({i[7:0], j[1:0]});
        for (i = 0; i < 256; i = i + 1)
            for (j = 3; j >= 0; j = j - 1) apply({i[7:0], j[1:0]});
        // data changes on the non-selected inputs must not disturb the output, selected one must pass through
        for (j = 0; j < 4; j = j + 1)
            for (i = 0; i < 256; i = i + 1) begin
                apply({8'h00, j[1:0]});
                apply({i[7:0], j[1:0]});
                apply({~i[7:0], j[1:0]});
            end
        // random transitions
        for (i = 0; i < 30000; i = i + 1) apply($urandom);
        // random, slower, with the clock sampler observing them
        for (i = 0; i < 300; i = i + 1) apply_slow($urandom);
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
