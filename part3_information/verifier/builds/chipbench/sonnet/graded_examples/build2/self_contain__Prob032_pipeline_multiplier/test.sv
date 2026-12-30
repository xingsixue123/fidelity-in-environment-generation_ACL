`timescale 1ns/1ps
// Inputs change 1ns after a posedge (optionally a garbage value first at +1ns and the real value at +6ns, i.e. between
// edges); rst_n changes at integer offsets 1..9 after a posedge. Outputs compared 4ns and 9ns after every posedge and 1ns
// after every rst_n change.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg        rst_n;
    reg  [3:0] mul_a, mul_b;
    wire [7:0] o_ref, o_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(o_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(o_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (o_ref !== o_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d a=%0d b=%0d mul_out ref=%0d dut=%0d rst_n=%b", $time, tag, mul_a, mul_b, o_ref, o_dut, rst_n);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end
    always @(rst_n) begin
        if ($time > 5) begin #1 check(3); end
    end

    task automatic cyc(input integer n); repeat (n) @(posedge clk); endtask

    // ---------------- operand generator (one new operand pair per clock cycle) ----------------
    integer mode = 0;       // 0 random, 1 a-major sweep, 2 reversed sweep, 3 hold, 4 zero bubbles, 5 b-major sweep, 6 extremes, 7 all zero
    integer idx = 0;
    reg     glitch = 0;
    reg [7:0] val = 8'h00;
    always @(posedge clk) begin
        idx = idx + 1;
        case (mode)
            0: val = $urandom;
            1: val = idx[7:0];
            2: val = ~idx[7:0];
            3: if (idx % 7 == 0) val = $urandom;
            4: val = (idx % 2) ? $urandom : 8'h00;
            5: val = {idx[3:0], idx[7:4]};
            6: begin
                   case ($urandom % 4)
                       0: val = {4'hF, 4'($urandom)};
                       1: val = {4'($urandom), 4'hF};
                       2: val = {4'h0, 4'($urandom)};
                       default: val = {4'($urandom), 4'h0};
                   endcase
               end
            default: val = 8'h00;
        endcase
        #1;
        if (glitch) begin
            {mul_a, mul_b} = $urandom;
            #5;
        end
        {mul_a, mul_b} = val;
    end

    task automatic setmode(input integer m, input g);
        begin mode = m; glitch = g; idx = 0; end
    endtask

    // reset pulse: assert 'a' ns after a posedge, keep it low 'h' ns, then release (never on an edge)
    task automatic rpulse(input integer a, input integer h);
        integer hh;
        begin
            hh = h;
            if (((a + hh) % 10) == 0) hh = hh + 1;
            @(posedge clk); #(a) rst_n = 0; #(hh) rst_n = 1;
        end
    endtask

    integer phase = 0;
    integer i, a, h, n;
    initial begin
        rst_n = 0; mul_a = 4'd5; mul_b = 4'd7;
        setmode(0, 0);
        cyc(3); #1 rst_n = 1;                 // release shortly after a posedge
        // exhaustive sweeps, back-to-back (throughput 1/cycle), all 256 pairs, three orders
        setmode(1, 0); cyc(300);
        setmode(2, 1); cyc(300);
        setmode(5, 0); cyc(300);
        setmode(7, 0); cyc(6);                // flush with zeros
        setmode(3, 0); cyc(200);              // operands held for several cycles
        setmode(4, 1); cyc(200);              // bubbles
        setmode(6, 0); cyc(300);              // extremes
        setmode(0, 1); cyc(500);              // random, with garbage between edges
        // directed asynchronous resets at every phase offset with a full pipeline of non-zero results
        setmode(6, 0);
        for (a = 1; a <= 9; a = a + 1) begin
            cyc(3 + a);
            rpulse(a, 3);                     // short pulse (may not cover an edge)
            cyc(8);
            rpulse(a, 14);                    // covers an edge
            cyc(8);
            rpulse(a, 27);                    // covers 2-3 edges
            cyc(8);
        end
        // reset followed by a long zero-latency check of the first results (inputs held non-zero during reset)
        setmode(3, 0);
        for (i = 0; i < 20; i = i + 1) begin
            cyc(4 + (i % 5));
            rpulse(1 + (i % 9), 12 + 10 * (i % 4));
        end
        cyc(10);
        // random stream with random resets running concurrently
        setmode(0, 1); phase = 2;
        cyc(3000);
        phase = 3;
        cyc(10);
        $finish;
    end

    // concurrent random async resets while operands stream
    initial begin
        wait (phase == 2);
        while (phase == 2) begin
            n = $urandom % 18;
            cyc(n);
            a = 1 + ($urandom % 9);
            h = 1 + ($urandom % 28);
            if (phase == 2) rpulse(a, h);
        end
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
