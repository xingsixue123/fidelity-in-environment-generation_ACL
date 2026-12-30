// Testbench: asynchronous FIFO (default parameters only).
// Three independent FIFO pairs with different clock relationships run in the same simulation:
//   pair 1: wclk period 70, rclk period 110     pair 2: wclk 110, rclk 70     pair 3: both 100, different phase
// Clock edges of all clocks avoid times = 3 (mod 10); outputs are sampled at times = 3 (mod 10) (never on an edge).
module Tb_afifo_pair #(parameter WH = 35, parameter WSTART = 35, parameter RH = 55, parameter RSTART = 57) ();
    reg wclk, rclk;
    initial begin wclk = 0; #WSTART wclk = 1; forever #WH wclk = ~wclk; end
    initial begin rclk = 0; #RSTART rclk = 1; forever #RH rclk = ~rclk; end

    reg        wrstn, rrstn;
    reg        winc, rinc;
    reg  [7:0] wdata;
    wire       wfull_r, rempty_r, wfull_d, rempty_d;
    wire [7:0] rdata_r, rdata_d;

    RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

    localparam W = 10;
    integer errors  = 0;
    integer samples = 0;
    reg     done    = 0;

    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            if (r !== d)                  // fast path: identical vectors (incl. X/Z) never differ
                for (i = 0; i < W; i = i + 1)
                    if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs({wfull_r, rempty_r, rdata_r}, {wfull_d, rempty_d, rdata_d}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t (pair WH=%0d RH=%0d) wrstn=%b rrstn=%b winc=%b rinc=%b | ref full=%b empty=%b rdata=%h | dut full=%b empty=%b rdata=%h",
                             $time, WH, RH, wrstn, rrstn, winc, rinc, wfull_r, rempty_r, rdata_r, wfull_d, rempty_d, rdata_d);
            end
        end
    endtask

    initial begin
        #3;
        forever begin
            check;
            #10;
        end
    end

    // ---------------- stimulus ----------------
    integer pw = 0;                       // write probability (percent), set by the master
    integer pr = 0;                       // read probability (percent)

    always @(posedge wclk) begin          // write side inputs change 10 after each wclk edge
        #10;
        winc  = (($urandom % 100) < pw);
        wdata = $urandom;
    end
    always @(posedge rclk) begin          // read side inputs change 10 after each rclk edge
        #10;
        rinc = (($urandom % 100) < pr);
    end

    integer i, k, j;
    initial begin
        winc = 0; rinc = 0; wdata = 0;
        wrstn = 1'b1; rrstn = 1'b1;
        pw = 100; pr = 100;
        #5 begin wrstn = 1'b0; rrstn = 1'b0; end     // real 1 -> 0 transition on both resets
        repeat (2) @(posedge wclk);
        pw = 0; pr = 0;                              // no traffic while the two domains leave reset at different times
        fork
            begin repeat (3) @(posedge wclk); #20 wrstn = 1'b1; end
            begin repeat (5) @(posedge rclk); #25 rrstn = 1'b1; end
        join
        #1500;
        // ---- idle, then reads while empty ----
        #1500;
        pr = 100; #1500; pr = 0; #500;
        // ---- fill, keep writing while full ----
        pw = 100; #6000;
        pw = 100; pr = 0; #2000;
        // ---- drain, keep reading while empty ----
        pw = 0; pr = 100; #7000;
        pr = 100; #1500;
        // ---- simultaneous full-rate read and write ----
        pw = 100; pr = 100; #4000;
        pw = 0; pr = 0; #1500;
        pw = 100; pr = 100; #1500;
        // ---- repeated fill / drain bursts of random length (many flag alignments) ----
        for (j = 0; j < 80; j = j + 1) begin
            k = 1 + ($urandom % 36);
            pr = 0; pw = 100;
            repeat (k) @(posedge wclk);
            #1;
            pw = 0;
            #(300 + 100 * ($urandom % 6));
            pr = 100;
            repeat (k + ($urandom % 3)) @(posedge rclk);
            #1;
            pr = 0;
            #(300 + 100 * ($urandom % 6));
        end
        // ---- bursts with partial drains, writes into a nearly full / nearly empty FIFO ----
        for (j = 0; j < 40; j = j + 1) begin
            pw = 100; pr = 0;
            repeat (14 + ($urandom % 6)) @(posedge wclk);
            pw = 100; pr = 100;
            repeat ($urandom % 8) @(posedge wclk);
            pw = 0; pr = 100;
            repeat (3 + ($urandom % 18)) @(posedge rclk);
            pw = 100; pr = 100;
            repeat ($urandom % 8) @(posedge rclk);
        end
        // ---- random traffic with different bias ----
        for (j = 0; j < 14; j = j + 1) begin
            case (j)
                0:  begin pw = 50;  pr = 50;  end
                1:  begin pw = 80;  pr = 30;  end
                2:  begin pw = 30;  pr = 80;  end
                3:  begin pw = 90;  pr = 90;  end
                4:  begin pw = 100; pr = 100; end
                5:  begin pw = 20;  pr = 20;  end
                6:  begin pw = 65;  pr = 55;  end
                7:  begin pw = 55;  pr = 65;  end
                8:  begin pw = 100; pr = 60;  end
                9:  begin pw = 60;  pr = 100; end
                10: begin pw = 10;  pr = 100; end
                11: begin pw = 100; pr = 10;  end
                12: begin pw = 40;  pr = 40;  end
                default: begin pw = 75; pr = 75; end
            endcase
            #40000;
        end
        pw = 0; pr = 100; #8000;
        pw = 0; pr = 0; #2000;
        done = 1;
    end
endmodule

module tb;
    Tb_afifo_pair #(.WH(35), .WSTART(35),  .RH(55), .RSTART(57)) p1 ();
    Tb_afifo_pair #(.WH(55), .WSTART(57),  .RH(35), .RSTART(35)) p2 ();
    Tb_afifo_pair #(.WH(50), .WSTART(50),  .RH(50), .RSTART(71)) p3 ();

    initial begin
        wait (p1.done && p2.done && p3.done);
        #100;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", p1.errors + p2.errors + p3.errors,
                                                   p1.samples + p2.samples + p3.samples);
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
