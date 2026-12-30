`timescale 1ns/1ps
// Testbench: settable hex counter (number/zero lag the internal count by one clock; async active-low reset).
// Stimulus (set, set_num) is applied at posedge+2; reset pulses are applied asynchronously at many offsets,
// including while set is high. All outputs compared every ns.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        set;
    reg  [3:0] set_num;
    wire       zero_ref, zero_dut;
    wire [3:0] num_ref, num_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(num_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(num_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;

    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({zero_ref, num_ref} !== {zero_dut, num_dut}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0d rst_n=%b set=%b set_num=%h exp zero=%b num=%h got zero=%b num=%h",
                                 $time, rst_n, set, set_num, zero_ref, num_ref, zero_dut, num_dut);
                end
            end
        end
    end

    task cyc(input integer n);
        begin
            repeat (n) @(posedge clk);
            #2;
        end
    endtask

    task rst_pulse(input integer off, input integer w);
        integer ww;
        begin
            ww = w;
            if (((off + ww) % 10) == 0) ww = ww + 1;
            @(posedge clk);
            #off;
            rst_n = 1'b0;
            #ww;
            rst_n = 1'b1;
        end
    endtask

    // one clock with set high and the given value
    task do_set(input [3:0] v);
        begin
            set = 1'b1; set_num = v;
            cyc(1);
            set = 1'b0;
        end
    endtask

    integer i, k;
    reg [31:0] lfsr;
    initial begin
        rst_n = 1'b0; set = 1'b0; set_num = 4'd0;
        lfsr = 32'h5EED_0027;
        cyc(2);
        chk = 1;
        cyc(1);
        rst_n = 1'b1;
        cyc(40);                         // free running through 2+ wraps (checks 0 -> zero pulse after wrap)
        // directed sets: every value, single-cycle set
        for (k = 0; k < 16; k = k + 1) begin
            do_set(k[3:0]);
            cyc(3);
        end
        // set directly followed by set, set held several cycles
        do_set(4'd5); do_set(4'd9); do_set(4'd0); do_set(4'd15); cyc(20);
        set = 1'b1; set_num = 4'd7; cyc(5); set_num = 4'd3; cyc(3); set = 1'b0; cyc(20);
        set = 1'b1; set_num = 4'd0; cyc(4); set = 1'b0; cyc(20);       // set to zero held: zero stays high
        do_set(4'd14); cyc(5);                                          // wrap right after set
        // reset in many phases (async, mid-cycle), set low
        for (k = 0; k < 12; k = k + 1) begin
            cyc(3 + k);
            rst_pulse(1 + (k % 8), 12 + k);
            cyc(2 + (k % 3));
        end
        // reset while set is high (reset wins), release with set still high -> internal gets set_num at the first edge
        for (k = 0; k < 6; k = k + 1) begin
            cyc(5 + k);
            set = 1'b1; set_num = (k * 3 + 1);
            cyc(1);
            rst_pulse(2 + k, 7 + k);
            cyc(1);
            set = 1'b0;
            cyc(20);
        end
        // short resets without an edge, reset deassert just before the clock edge
        for (k = 0; k < 6; k = k + 1) begin
            cyc(4 + k);
            rst_pulse(1 + k, 2);
            cyc(5);
            rst_pulse(4, 5 + 1);
            cyc(20);
        end
        // random stress
        for (i = 0; i < 4000; i = i + 1) begin
            lfsr = {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            set     = (lfsr[3:0] < 3);
            set_num = lfsr[11:8];
            if (lfsr[20:14] == 0) begin
                rst_pulse(1 + (lfsr[23:21] % 8), 1 + (lfsr[27:24] % 9) + (lfsr[28] ? 10 : 0));
                #0;
            end
            cyc(1);
        end
        set = 1'b0;
        cyc(40);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
