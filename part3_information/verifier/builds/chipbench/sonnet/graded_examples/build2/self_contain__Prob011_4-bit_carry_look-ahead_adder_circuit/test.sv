`timescale 1ns/1ps
// Combinational 4-bit carry look-ahead adder: exhaustive over A_in x B_in x C_1 (512 combinations), all
// single-bit input transitions, and random transitions; compared 1 ns after every input change (so
// intermediate glitches are not judged) and twice per clock period by the free-running sampling clock
// (clk is not connected to the designs).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg [3:0] A_in, B_in;
    reg C_1;
    wire [3:0] S_ref, S_dut;
    wire CO_ref, CO_dut;

    RefModule ref_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
    TopModule dut_i (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

    integer errors = 0, samples = 0;
    reg started = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({CO_ref, S_ref} !== {CO_dut, S_dut}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d A=%h B=%h Cin=%b ref CO=%b S=%h dut CO=%b S=%h",
                                          $time, tag, A_in, B_in, C_1, CO_ref, S_ref, CO_dut, S_dut);
            end
        end
    endtask

    // sampling process: twice per clock period
    always @(posedge clk) if (started) begin
        #4 check(1);
        #5 check(2);
    end

    // apply new inputs (never exactly on a clock edge), compare after they settled
    task automatic apply(input [8:0] v);
        begin
            if ($time % 5 == 0) #1;
            {A_in, B_in, C_1} = v;
            started = 1;
            #1 check(10);
        end
    endtask
    // hold longer: one combination per clock period with several compare points
    task automatic apply_slow(input [8:0] v);
        begin
            @(posedge clk); #1;
            {A_in, B_in, C_1} = v;
            started = 1;
            #1 check(11);
            #2 check(12);
        end
    endtask

    integer i, j;
    initial begin
        {A_in, B_in, C_1} = 9'b0;
        // exhaustive, one combination per clock period (several compare points each)
        for (i = 0; i < 512; i = i + 1) apply_slow(i[8:0]);
        for (i = 511; i >= 0; i = i - 1) apply_slow(i[8:0]);
        // exhaustive, fast: ascending, descending, A/B swapped order
        for (i = 0; i < 512; i = i + 1) apply(i[8:0]);
        for (i = 511; i >= 0; i = i - 1) apply(i[8:0]);
        for (i = 0; i < 16; i = i + 1)
            for (j = 0; j < 32; j = j + 1) begin
                apply({j[4:1], i[3:0], j[0]});
            end
        // carry propagation corner cases: full ripple, no ripple, generate at each position
        apply({4'hF, 4'h0, 1'b1}); apply({4'hF, 4'h0, 1'b0}); apply({4'h7, 4'h8, 1'b1}); apply({4'h7, 4'h8, 1'b0});
        apply({4'hF, 4'hF, 1'b1}); apply({4'h0, 4'h0, 1'b0}); apply({4'h0, 4'h1, 1'b1});
        // all single-bit transitions from every state
        for (i = 0; i < 512; i = i + 1)
            for (j = 0; j < 9; j = j + 1) begin
                apply(i[8:0]);
                apply(i[8:0] ^ (9'b1 << j));
            end
        // transitions between every state and a set of other states (16 per state, pseudo-random targets)
        for (i = 0; i < 512; i = i + 1)
            for (j = 0; j < 16; j = j + 1) begin
                apply(i[8:0]);
                apply($urandom);
            end
        // random transitions
        for (i = 0; i < 60000; i = i + 1) apply($urandom);
        for (i = 0; i < 300; i = i + 1) apply_slow($urandom);
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
