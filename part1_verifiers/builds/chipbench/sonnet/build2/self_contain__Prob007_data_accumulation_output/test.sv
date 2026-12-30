// Testbench: serial data accumulation (4 x 8 bit -> 10 bit), valid/ready handshakes on both sides.
// The prompt does not say whether the active-low reset is sync or async: reset is only asserted/released
// at posedge+3 and held across at least one edge; the sample taken in the cycle where reset is asserted
// mid-cycle (posedge+8) is masked so that both styles are accepted.
// The prompt does not give a reset value for data_out: data_out is compared only after an input has been
// accepted since the last reset (before that it is "don't care").
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;                 // posedge at 5, 15, 25, ...

    reg        rst_n   = 1'b1;
    reg [7:0]  data_in = 8'd0;
    reg        valid_a = 1'b0;
    reg        ready_b = 1'b0;

    wire        ready_a_r, ready_a_d, valid_b_r, valid_b_d;
    wire [9:0]  dout_r, dout_d;

    RefModule u_ref (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_r), .valid_b(valid_b_r), .data_out(dout_r));
    TopModule u_dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                     .ready_a(ready_a_d), .valid_b(valid_b_d), .data_out(dout_d));

    integer errors = 0, samples = 0, shown = 0;
    integer e_ra = 0, e_vb = 0, e_do = 0;
    reg dknown = 1'b0;          // data_out defined (an input was accepted since the last reset)
    reg will_take = 1'b0;

    task chk;
        reg bad;
        begin
            samples = samples + 1;
            bad = 1'b0;
            if (ready_a_r !== ready_a_d) begin bad = 1'b1; e_ra = e_ra + 1; end
            if (valid_b_r !== valid_b_d) begin bad = 1'b1; e_vb = e_vb + 1; end
            if (dknown && (dout_r !== dout_d)) begin bad = 1'b1; e_do = e_do + 1; end
            if (bad) begin
                errors = errors + 1;
                if (shown < 10) begin
                    shown = shown + 1;
                    $display("MISMATCH t=%0t rst_n=%b va=%b rb=%b din=%0d : ref(ready_a=%b valid_b=%b dout=%0d) dut(ready_a=%b valid_b=%b dout=%0d) dknown=%b",
                             $time, rst_n, valid_a, ready_b, data_in, ready_a_r, valid_b_r, dout_r, ready_a_d, valid_b_d, dout_d, dknown);
                end
            end
        end
    endtask

    // One cycle. Entry/exit time is posedge+3.
    // rmode 0: plain; 2: assert reset (stays low, sample B masked); 3: release reset
    task cyc(input v, input [7:0] d, input r, input integer rmode);
        begin
            valid_a = v; data_in = d; ready_b = r;
            if (rmode == 2) rst_n = 1'b0;
            if (rmode == 3) rst_n = 1'b1;
            #5;                                              // posedge+8
            if (rmode != 2) chk;
            will_take = rst_n && valid_a && ready_a_r;
            @(posedge clk); #2;
            if (!rst_n) dknown = 1'b0;
            else if (will_take) dknown = 1'b1;
            chk; #1;
        end
    endtask

    task rst_hold(input integer k);
        integer i;
        begin
            cyc($urandom, $urandom, $urandom, 2);
            for (i = 1; i < k; i = i + 1) cyc($urandom, $urandom, $urandom, 0);
            cyc($urandom, $urandom, $urandom, 3);
        end
    endtask

    // random traffic: valid_a probability pv, ready_b probability pr (percent), random resets prst/1000
    task rnd(input integer n, input integer pv, input integer pr, input integer prst, input integer ext);
        integer i, rr;
        reg [7:0] dd;
        begin
            for (i = 0; i < n; i = i + 1) begin
                rr = $urandom_range(0, 999);
                case (ext)
                    1: dd = $urandom_range(0, 1) ? 8'hFF : 8'h00;
                    2: dd = 8'hFF;
                    default: dd = $urandom;
                endcase
                if (rr < prst) rst_hold($urandom_range(1, 3));
                else cyc(($urandom_range(0, 99) < pv), dd, ($urandom_range(0, 99) < pr), 0);
            end
        end
    endtask

    integer k, j;
    initial begin
        // initial reset (rst_n falls at t=1); compare from the first edge on
        #1 rst_n = 1'b0;
        @(posedge clk); #3;                  // t=8 = posedge+3
        cyc(1, 8'h11, 1, 0); cyc(1, 8'h22, 0, 0); cyc(0, 8'h33, 1, 0);   // reset held over 3 more edges
        cyc(1, 8'h44, 1, 3);                 // release (valid_a=1, ready_b=1)
        // full speed, no stalls, no bubbles
        for (k = 0; k < 64; k = k + 1) cyc(1, 8'h10 + k, 1, 0);
        // extremes: 4 x 255 = 1020 and zeros
        for (k = 0; k < 16; k = k + 1) cyc(1, 8'hFF, 1, 0);
        for (k = 0; k < 16; k = k + 1) cyc(1, 8'h00, 1, 0);
        // downstream not ready for a while after valid_b rises (every stall length), upstream keeps offering data
        for (k = 0; k < 12; k = k + 1) begin
            for (j = 0; j < 4; j = j + 1) cyc(1, 8'h80 + k * 4 + j, 0, 0);       // group of 4 (ready_b low)
            for (j = 0; j < k; j = j + 1) cyc(1, 8'hF0 - j, 0, 0);               // stalled: inputs not accepted
            cyc(1, 8'h5A, 1, 0);                                                // handshake + new input in the same cycle
            cyc(0, 8'h00, 1, 0);
        end
        // ready_b pulses while valid_b is low have no effect; valid_a gaps
        for (k = 0; k < 40; k = k + 1) cyc((k % 3) != 1, 8'h20 + k * 5, k[0], 0);
        // handshake without new input, then idle with ready_b high / low
        for (k = 0; k < 8; k = k + 1) begin
            for (j = 0; j < 4; j = j + 1) cyc(1, 8'hC0 + j + k, k[0], 0);
            for (j = 0; j < 3; j = j + 1) cyc(0, 8'h00, 1, 0);
            for (j = 0; j < 2; j = j + 1) cyc(0, 8'h00, 0, 0);
        end
        // resets: in the middle of a group, while valid_b is waiting for ready_b, right at the 4th input
        for (k = 1; k <= 4; k = k + 1) begin
            for (j = 0; j < k; j = j + 1) cyc(1, 8'hA0 + j, 1, 0);
            rst_hold(k);
            for (j = 0; j < 9; j = j + 1) cyc(1, 8'h3C + j, 1, 0);
        end
        for (k = 0; k < 4; k = k + 1) begin
            for (j = 0; j < 4; j = j + 1) cyc(1, 8'h77 + j, 0, 0);
            for (j = 0; j < k; j = j + 1) cyc(1, 8'h99, 0, 0);
            rst_hold(1 + k);
            for (j = 0; j < 10; j = j + 1) cyc(1, 8'h12 + j * 3, (j > 4), 0);
        end
        // random traffic: (valid_a %, ready_b %, resets/1000, data style)
        rnd(2500, 100, 100, 0, 0);
        rnd(2500, 100, 50, 0, 0);
        rnd(2500, 100, 10, 0, 0);
        rnd(2500, 50, 100, 0, 0);
        rnd(2500, 50, 50, 0, 0);
        rnd(2500, 30, 30, 0, 0);
        rnd(2500, 80, 20, 0, 0);
        rnd(2500, 10, 90, 0, 0);
        rnd(1500, 100, 70, 0, 1);
        rnd(1500, 90, 80, 0, 2);
        rnd(4000, 100, 100, 8, 0);
        rnd(4000, 100, 40, 12, 0);
        rnd(4000, 60, 60, 20, 0);
        rnd(4000, 90, 25, 30, 1);
        rnd(300, 100, 100, 0, 0);
        #1 $finish;
    end

    final begin
        $display("Hint: ready_a mismatches=%0d valid_b mismatches=%0d data_out mismatches=%0d", e_ra, e_vb, e_do);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
