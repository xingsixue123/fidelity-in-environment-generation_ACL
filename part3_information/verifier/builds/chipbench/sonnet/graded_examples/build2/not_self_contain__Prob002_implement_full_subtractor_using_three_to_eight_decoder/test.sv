`timescale 1ns/1ps
// Combinational full subtractor (A - B - Ci): exhaustive over all 8 input combinations, all 64 ordered transitions
// between them, compared 1 ns after every input change and twice per clock period by the free-running
// sampling clock (clk is not connected to the designs).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg A, B, Ci;
    wire D_ref, Co_ref, D_dut, Co_dut;

    RefModule ref_i (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
    TopModule dut_i (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

    integer errors = 0, samples = 0;
    reg started = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({D_ref, Co_ref} !== {D_dut, Co_dut}) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d A=%b B=%b Ci=%b ref D=%b Co=%b dut D=%b Co=%b",
                                          $time, tag, A, B, Ci, D_ref, Co_ref, D_dut, Co_dut);
            end
        end
    endtask

    // sampling process: twice per clock period
    always @(posedge clk) if (started) begin
        #4 check(1);
        #5 check(2);
    end

    // apply new inputs (never exactly on a clock edge), compare after they settled
    task automatic apply(input [2:0] v);
        begin
            if ($time % 5 == 0) #1;
            {A, B, Ci} = v;
            started = 1;
            #1 check(10);
        end
    endtask
    // hold longer: one combination per clock period with several compare points
    task automatic apply_slow(input [2:0] v);
        begin
            @(posedge clk); #1;
            {A, B, Ci} = v;
            started = 1;
            #1 check(11);
            #2 check(12);
        end
    endtask

    integer i, j, k;
    initial begin
        {A, B, Ci} = 3'b000;
        // exhaustive, one combination per clock period
        for (i = 0; i < 8; i = i + 1) apply_slow(i[2:0]);
        for (i = 7; i >= 0; i = i - 1) apply_slow(i[2:0]);
        // every ordered transition i -> j, repeated with different dwell times
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                apply_slow(i[2:0]); apply_slow(j[2:0]);
            end
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 8; j = j + 1) begin
                apply(i[2:0]); #2 check(13); apply(j[2:0]); #3 check(14);
            end
        // single input toggles
        for (i = 0; i < 8; i = i + 1)
            for (j = 0; j < 3; j = j + 1) begin
                apply(i[2:0]); apply(i[2:0] ^ (3'b1 << j)); apply(i[2:0]);
            end
        // random
        for (i = 0; i < 3000; i = i + 1) apply($urandom);
        for (i = 0; i < 200; i = i + 1) apply_slow($urandom);
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #100000000; $display("TIMEOUT"); $finish; end
endmodule
