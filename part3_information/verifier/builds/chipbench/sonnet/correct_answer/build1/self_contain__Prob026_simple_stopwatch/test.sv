`timescale 1ns/1ps
module tb;
    reg        clk   = 1'b0;
    reg        rst_n = 1'b0;
    wire [5:0] sec_r, min_r, sec_d, min_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .second(sec_r), .minute(min_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .second(sec_d), .minute(min_d));

    // period 20: posedge at 10,30,...; negedge 20,40,...
    always #10 clk = ~clk;

    integer errors  = 0;
    integer samples = 0;
    reg     cmp_en  = 1'b0;
    integer seed    = 32'h5eed0026;

    task chk;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                if ({sec_d, min_d} !== {sec_r, min_r}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst_n=%b second dut=%0d ref=%0d minute dut=%0d ref=%0d",
                                 $time, rst_n, sec_d, sec_r, min_d, min_r);
                end
            end
        end
    endtask

    // sample at +1,+4,+8,+9,+11,+14,+18,+19 after every rising edge (stimulus only changes at +3,+7,+13,+17)
    always @(posedge clk) begin
        #1 chk; #3 chk; #4 chk; #1 chk; #2 chk; #3 chk; #4 chk; #1 chk;
    end

    function integer rnd(input integer n);
        reg [31:0] r;
        begin
            r = $random(seed);
            rnd = r % n;
        end
    endfunction

    function integer offs(input integer k);
        begin
            case (k % 4) 0: offs = 3; 1: offs = 7; 2: offs = 13; default: offs = 17; endcase
        end
    endfunction

    // stimulus is anchored at posedge + 1.  One clock period; rst_n gets rv at offset roff (0 = unchanged)
    task cyc(input rv, input integer roff);
        begin
            if (roff != 0) begin #(roff - 1); rst_n = rv; end
            @(posedge clk);
            #1;
        end
    endtask

    // rst_n low pulse containing no clock edge: low at +a, high at +b (rst_n must be 1 before)
    task rpulse(input integer a, input integer b);
        begin
            #(a - 1); rst_n = 1'b0; #(b - a); rst_n = 1'b1;
            @(posedge clk);
            #1;
        end
    endtask

    task rp(input integer q);
        begin
            case (q % 6) 0: rpulse(3,7); 1: rpulse(3,13); 2: rpulse(3,17); 3: rpulse(7,13); 4: rpulse(7,17); default: rpulse(13,17); endcase
        end
    endtask

    task rst_event(input integer len, input integer aoff, input integer roff);
        integer n;
        begin
            cyc(1'b0, aoff);
            for (n = 1; n < len; n = n + 1) cyc(1'b0, 0);
            cyc(1'b1, roff);
        end
    endtask

    // run (rst_n high) until the reference shows (s, m) after a clock edge
    task run_until(input [5:0] s, input [5:0] m);
        begin
            while (!(sec_r === s && min_r === m)) cyc(1'b1, 0);
        end
    endtask

    integer p, r, i;

    initial begin
        @(posedge clk);
        #1;
        cmp_en = 1'b1;
        cyc(1'b0, 0);
        cyc(1'b0, 0);
        cyc(1'b1, 13);                 // release between edges
        // one complete run: 60 minutes, then paused
        repeat (3601 + 150) cyc(1'b1, 0);
        // reset while paused (low pulse without edge), the stopwatch must restart
        rp(1);
        repeat (130) cyc(1'b1, 0);
        // reset after N edges for N = 1..130, several offsets / lengths
        for (p = 1; p <= 130; p = p + 1) begin
            repeat (p) cyc(1'b1, 0);
            case (p % 6)
                0: rst_event(1, 3, 13);
                1: rst_event(1, 7, 17);
                2: rst_event(2, 13, 3);
                3: rst_event(1, 17, 7);
                4: rst_event(3, 3, 17);
                default: rst_event(1, 13, 13);
            endcase
        end
        // reset pulses with no clock edge inside
        for (p = 0; p < 60; p = p + 1) begin
            repeat (p % 23 + 1) cyc(1'b1, 0);
            rp(p);
            repeat (p % 5 + 1) cyc(1'b1, 0);
        end

        // reset exactly around the end of the 60-minute run (and around the one-minute boundary)
        for (i = 0; i < 4; i = i + 1) begin
            rst_event(1, 13, 13);
            run_until(6'd59, 6'd59);
            case (i)
                0: begin run_until(6'd60, 6'd59); rst_event(1, 17, 13); end        // reset just before the last increment edge
                1: begin run_until(6'd60, 6'd59); rst_event(2, 3, 7); end
                2: begin run_until(6'd60, 6'd59); cyc(1'b1, 0); cyc(1'b1, 0); rst_event(1, 3, 17); end  // paused state
                default: begin cyc(1'b1, 0); cyc(1'b1, 0); cyc(1'b1, 0); rpulse(7, 13); end   // reset pulse while paused
            endcase
            repeat (70) cyc(1'b1, 0);
        end
        // reset while second = 60 / 1 inside a run
        for (i = 0; i < 6; i = i + 1) begin
            rst_event(1, 13, 13);
            run_until(6'd60, 6'd5 + i);
            rst_event(1, offs(i), offs(i + 1));
            run_until(6'd1, 6'd2);
            rpulse(3 + 4 * (i % 2), 13 + 4 * (i % 2));
            repeat (70) cyc(1'b1, 0);
        end

        // random resets
        repeat (6000) begin
            r = rnd(400);
            if (r < 2)       rst_event(1 + rnd(3), offs(rnd(4)), offs(rnd(4)));
            else if (r < 4)  rp(rnd(6));
            else             cyc(1'b1, 0);
        end
        // a last long uninterrupted run into the pause
        rst_event(1, 13, 13);
        repeat (3601 + 40) cyc(1'b1, 0);
        #25;
        $finish;
    end

    initial begin
        #400000000;
        $display("TIMEOUT");
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
