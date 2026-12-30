`timescale 1ns/1ps
// Testbench: overlapping 1011 detector, active-low reset (sync/async style not specified).
// Clock period 10 (posedge at 5,15,...). Per cycle (edge at t0): sample t0+1, drive data / rst at
// t0+3, sample t0+4, optional second rst change at t0+6, sample t0+7, sample t0+9.
// Reset is only ever applied so that it is low across at least one posedge; samples taken
// between an assertion of reset and the next posedge are skipped (sync vs async implementations
// legitimately differ there).
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst;
    reg  data;
    wire r_flag, d_flag;

    RefModule ref_i (.clk(clk), .rst(rst), .data(data), .flag(r_flag));
    TopModule dut   (.clk(clk), .rst(rst), .data(data), .flag(d_flag));

    integer seed   = 32'h5bd1e995;
    integer errors = 0;
    integer nsamp  = 0;
    reg     chk    = 1'b0;
    reg     rst_at_edge = 1'b1;

    always @(posedge clk) rst_at_edge = rst;

    function integer rn(input integer m);
        integer x;
        begin
            x  = $random(seed);
            x  = x & 32'h7fffffff;
            rn = x % m;
        end
    endfunction

    task sample;
        begin
            if (chk && !(rst_at_edge === 1'b1 && rst === 1'b0)) begin
                nsamp = nsamp + 1;
                if (r_flag !== d_flag) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("ERR t=%0d rst=%b data=%b ref flag=%b | dut flag=%b", $time, rst, data, r_flag, d_flag);
                end
            end
        end
    endtask

    // The bit that would follow a just-completed 1011 (accept state) is always driven as 0: the prompt does not pin down
    // what 'overlapping detection' must do when 1011 is directly followed by a 1 (one valid reading restarts from the
    // trailing 1, another known-correct solution drops that bit), so that single corner is deliberately not exercised.
    task step(input ra, input rb, input d);
        begin
            @(posedge clk);
            #1 sample;
            #2 begin rst = ra; data = (ref_i.state === 3'd4) ? 1'b0 : d; end
            #1 sample;
            #2 rst = rb;
            #1 sample;
            #2 sample;
        end
    endtask

    task bitn(input d);
        step(1'b1, 1'b1, d);
    endtask

    // send n bits of w, MSB first
    task sendw(input [31:0] w, input integer n);
        integer i;
        begin
            for (i = n - 1; i >= 0; i = i - 1) bitn(w[i]);
        end
    endtask

    task flush(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) bitn(1'b0);
        end
    endtask

    // reset sequences. rt: 0 = low from t0+3 for h edges, 1 = falls at t0+6, low for h edges, 2 = low 1 edge
    task do_reset(input integer rt, input integer h);
        integer i;
        begin
            case (rt)
                0: begin for (i = 0; i < h; i = i + 1) step(1'b0, 1'b0, rn(2)); end
                default: begin step(1'b1, 1'b0, rn(2)); for (i = 1; i < h; i = i + 1) step(1'b0, 1'b0, rn(2)); end
            endcase
        end
    endtask

    task rand_bits(input integer n, input integer p1, input integer prst);
        integer i, m, h;
        begin
            for (i = 0; i < n; i = i + 1) begin
                if (rn(1000) < prst) begin
                    m = rn(2);
                    h = 1 + rn(3);
                    do_reset(m, h);
                end else
                    bitn(rn(100) < p1);
            end
        end
    endtask

    integer a, b, c, w, k;
    reg [31:0] pre_w;
    integer    pre_n;

    initial begin
        rst = 1'b1; data = 1'b0;
        #2 rst = 1'b0;
        @(posedge clk);
        #1 chk = 1'b1;
        // reset held with bits that would form a match (must be ignored)
        step(1'b0, 1'b0, 1'b1); step(1'b0, 1'b0, 1'b0); step(1'b0, 1'b0, 1'b1); step(1'b0, 1'b0, 1'b1);
        // directed sequences, each after a reset
        for (k = 0; k < 14; k = k + 1) begin
            do_reset(0, 1);
            case (k)
                0:  begin sendw(32'b1011, 4); flush(4); end
                1:  begin sendw(32'b10110111, 8); flush(4); end
                2:  begin sendw(32'b10111011, 8); flush(4); end
                3:  begin sendw(32'b1011011011, 10); flush(4); end
                4:  begin sendw(32'b10110110110110, 14); flush(4); end
                5:  begin sendw(32'b101, 3); flush(5); end
                6:  begin sendw(32'b1010, 4); sendw(32'b1011, 4); flush(4); end
                7:  begin sendw(32'b11011, 5); flush(4); end
                8:  begin sendw(32'b0000, 4); sendw(32'b1111, 4); flush(4); end
                9:  begin sendw(32'b1011, 4); sendw(32'b1011, 4); sendw(32'b1011, 4); flush(4); end
                10: begin sendw(32'b10101011, 8); flush(4); end
                11: begin sendw(32'b1011, 4); bitn(1'b1); bitn(1'b1); bitn(1'b0); bitn(1'b1); bitn(1'b1); flush(4); end
                12: begin sendw(32'b1011, 4); sendw(32'b0, 8); sendw(32'b1011, 4); flush(4); end
                default: begin sendw(32'b0111, 4); sendw(32'b1011, 4); sendw(32'b10, 2); flush(4); end
            endcase
        end
        // reset in the middle of / right after a pattern, all positions and styles
        for (a = 0; a < 7; a = a + 1)
            for (b = 0; b < 2; b = b + 1)
                for (c = 0; c < 4; c = c + 1)
                    for (k = 0; k < 3; k = k + 1) begin
                        case (a)
                            0: begin pre_w = 32'b1011;    pre_n = 4; end
                            1: begin pre_w = 32'b101;     pre_n = 3; end
                            2: begin pre_w = 32'b10;      pre_n = 2; end
                            3: begin pre_w = 32'b1;       pre_n = 1; end
                            4: begin pre_w = 32'b10110;   pre_n = 5; end
                            5: begin pre_w = 32'b1011011; pre_n = 7; end
                            default: begin pre_w = 32'b1010; pre_n = 4; end
                        endcase
                        flush(2);
                        sendw(pre_w, pre_n);
                        for (w = 0; w < c; w = w + 1) bitn(w[0] ^ a[0]);   // optional idle-ish bits
                        do_reset(b, 1 + k);
                        case (k)
                            0: sendw(32'b011, 3);
                            1: sendw(32'b1011, 4);
                            default: sendw(32'b11, 2);
                        endcase
                        flush(4);
                    end
        // exhaustive 10-bit words after reset
        for (w = 0; w < 1024; w = w + 1) begin
            do_reset(w % 2, 1);
            sendw(w, 10);
            flush(3);
        end
        // long random streams
        rand_bits(12000, 50, 0);
        rand_bits(8000, 70, 0);
        rand_bits(8000, 35, 0);
        rand_bits(12000, 55, 25);
        rand_bits(6000, 60, 80);
        flush(4);
        #1 $finish;
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, nsamp);
endmodule
