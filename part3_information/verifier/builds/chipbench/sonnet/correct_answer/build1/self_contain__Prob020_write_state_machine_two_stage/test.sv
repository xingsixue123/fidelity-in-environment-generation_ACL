`timescale 1ns/1ps
module tb;
    reg  clk  = 1'b0;
    reg  rst  = 1'b0;
    reg  data = 1'b0;
    wire flag_ref, flag_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    // period 20: posedge at 10,30,...; negedge 20,40,...
    always #10 clk = ~clk;

    integer errors  = 0;
    integer samples = 0;
    reg     cmp_en  = 1'b0;
    integer seed    = 32'h5eed0020;

    task chk;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                if (flag_dut !== flag_ref) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b data=%b flag dut=%b ref=%b", $time, rst, data, flag_dut, flag_ref);
                end
            end
        end
    endtask

    // sample at +1,+4,+8,+9,+11,+14,+18,+19 after every rising edge (stimulus only changes at +3,+7,+13,+17, glitch at +2)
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

    // one clock period starting at a posedge:
    //   rst gets rv at offset roff (0 = unchanged); data gets dv at offset doff (3..17);
    //   gl=1: data is first set to a random junk value at +2 (it must not influence the outputs)
    task cyc(input rv, input integer roff, input dv, input integer doff, input gl);
        integer prev, k, bp;
        begin
            prev = 0;
            for (k = 0; k < 5; k = k + 1) begin
                case (k) 0: bp = 2; 1: bp = 3; 2: bp = 7; 3: bp = 13; default: bp = 17; endcase
                #(bp - prev);
                prev = bp;
                if (gl && bp == 2) data = rnd(2);
                if (bp == roff) rst = rv;
                if (bp == doff) data = dv;
            end
            @(posedge clk);
        end
    endtask

    task step(input dv);        // plain cycle
        begin cyc(1'b1, 0, dv, 13, 0); end
    endtask

    task rstep(input dv);       // plain cycle with rst staying low
        begin cyc(1'b0, 0, dv, 13, 0); end
    endtask

    // rst low pulse between two edges: low at +a, high at +b (rst must be 1 before); data = dv
    task rpulse(input integer a, input integer b, input dv);
        begin
            #2; data = dv;
            #(a - 2); rst = 1'b0; #(b - a); rst = 1'b1;
            @(posedge clk);
        end
    endtask

    // assert reset at offset aoff (data dv), hold for len edges (data dv), release at roff
    task rst_event(input integer len, input integer aoff, input integer roff, input dv);
        integer n;
        begin
            cyc(1'b0, aoff, dv, 13, 0);
            for (n = 1; n < len; n = n + 1) cyc(1'b0, 0, dv, 13, 0);
            cyc(1'b1, roff, dv, 13, 0);
        end
    endtask

    // go from reset to state k by k ones (state S0 assumed after reset)
    task goto_state(input integer k);
        integer n;
        begin
            for (n = 0; n < k; n = n + 1) step(1'b1);
        end
    endtask

    integer i, j, k, r, pr, mode;
    reg [9:0] seqv;

    initial begin
        @(posedge clk);
        cmp_en = 1'b1;
        rstep(1'b1);                 // data high while in reset: must stay in S0
        rstep(1'b1);
        cyc(1'b1, 13, 1'b1, 17, 0);  // release between edges, data = 1 at the first edge with rst high
        // walk through all states
        for (i = 0; i < 12; i = i + 1) step(1'b1);
        for (i = 0; i < 6; i = i + 1)  step(1'b0);
        for (i = 0; i < 12; i = i + 1) step(1'b1);
        step(1'b0); step(1'b0); step(1'b1); step(1'b1); step(1'b0); step(1'b1);

        // per state: hold zeros, S4 exits
        for (k = 0; k <= 4; k = k + 1) begin
            rst_event(1, 13, 13, 1'b0);
            goto_state(k);
            repeat (5) step(1'b0);
            step(1'b1); step(1'b0); step(1'b0);
        end

        // all 10-bit data sequences after a reset
        for (i = 0; i < 1024; i = i + 1) begin
            seqv = i;
            rst_event(1, offs(i), offs(i / 4), seqv[0]);
            for (j = 0; j < 10; j = j + 1) step(seqv[j]);
        end

        // reset in every state, various offsets/lengths/data
        for (k = 0; k <= 5; k = k + 1) begin
            for (j = 0; j < 4; j = j + 1) begin
                for (i = 0; i < 4; i = i + 1) begin
                    rst_event(1, 13, 13, 1'b0);
                    goto_state(k);         // k=4,5: S4 and S1 after S4+1
                    step(1'b1);            // move one more
                    goto_state(k % 3);
                    case (i)
                        0: rst_event(1 + j, offs(j), offs(j + 1), 1'b1);
                        1: rst_event(1 + j, offs(j + 1), offs(j + 3), 1'b0);
                        2: begin rpulse(3 + 4 * (j % 2), 13 + 4 * (j / 2 % 2), 1'b1); end
                        default: begin rpulse(3, 17, 1'b0); rpulse(7, 13, 1'b1); end
                    endcase
                    repeat (6) step(1'b1);
                    repeat (2) step(1'b0);
                end
            end
        end

        // reset exactly while flag is high, check flag drops at once, and stays low through released period
        for (j = 0; j < 4; j = j + 1) begin
            rst_event(1, 13, 13, 1'b0);
            goto_state(4);
            cyc(1'b1, 0, 1'b0, 3 + 4 * j, 0);       // S4: flag high
            rst_event(2, offs(j), offs(j + 2), 1'b1);
            step(1'b1); step(1'b1); step(1'b0);
        end

        // random, with different data densities
        for (mode = 0; mode < 6; mode = mode + 1) begin
            for (i = 0; i < 2500; i = i + 1) begin
                case (mode % 3) 0: pr = 50; 1: pr = 85; default: pr = 20; endcase
                r = rnd(100);
                if (r < 2)      rst_event(1 + rnd(3), offs(rnd(4)), offs(rnd(4)), rnd(2));
                else if (r < 3) rpulse(3 + 4 * rnd(2), 13 + 4 * rnd(2), rnd(2));
                else            cyc(1'b1, 0, (rnd(100) < pr), offs(rnd(4)), (rnd(100) < 30));
            end
        end
        repeat (10) step(1'b0);
        #25;
        $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
