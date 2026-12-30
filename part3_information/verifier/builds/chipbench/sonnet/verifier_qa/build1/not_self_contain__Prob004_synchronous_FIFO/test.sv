// Testbench: synchronous FIFO. Main instance uses the design's default parameters (WIDTH=8, DEPTH=16);
// two more instances use named overrides (WIDTH=8/DEPTH=4 and WIDTH=8/DEPTH=32). All share the same stimulus.
module tb;
    reg clk = 0;
    always #50 clk = ~clk;                 // posedge at 50+100k

    reg        rst_n;
    reg        winc, rinc;
    reg  [7:0] wdata;

    wire       wfull_r,  rempty_r,  wfull_d,  rempty_d;
    wire [7:0] rdata_r,  rdata_d;
    wire       wfull_r4, rempty_r4, wfull_d4, rempty_d4;
    wire [7:0] rdata_r4, rdata_d4;
    wire       wfull_r32, rempty_r32, wfull_d32, rempty_d32;
    wire [7:0] rdata_r32, rdata_d32;

    // default parameters
    RefModule ref_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));
    // DEPTH = 4
    RefModule #(.WIDTH(8), .DEPTH(4)) ref4_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r4), .rempty(rempty_r4), .rdata(rdata_r4));
    TopModule #(.WIDTH(8), .DEPTH(4)) dut4_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d4), .rempty(rempty_d4), .rdata(rdata_d4));
    // DEPTH = 32
    RefModule #(.WIDTH(8), .DEPTH(32)) ref32_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_r32), .rempty(rempty_r32), .rdata(rdata_r32));
    TopModule #(.WIDTH(8), .DEPTH(32)) dut32_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_d32), .rempty(rempty_d32), .rdata(rdata_d32));

    localparam W = 30;
    integer errors  = 0;
    integer samples = 0;

    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    wire [W-1:0] vref = {wfull_r, rempty_r, rdata_r, wfull_r4, rempty_r4, rdata_r4, wfull_r32, rempty_r32, rdata_r32};
    wire [W-1:0] vdut = {wfull_d, rempty_d, rdata_d, wfull_d4, rempty_d4, rdata_d4, wfull_d32, rempty_d32, rdata_d32};

    task automatic check;
        begin
            samples = samples + 1;
            if (differs(vref, vdut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b winc=%b rinc=%b wdata=%h | D16 ref full/empty/data=%b%b/%h dut=%b%b/%h | D4 ref=%b%b/%h dut=%b%b/%h | D32 ref=%b%b/%h dut=%b%b/%h",
                             $time, rst_n, winc, rinc, wdata,
                             wfull_r, rempty_r, rdata_r, wfull_d, rempty_d, rdata_d,
                             wfull_r4, rempty_r4, rdata_r4, wfull_d4, rempty_d4, rdata_d4,
                             wfull_r32, rempty_r32, rdata_r32, wfull_d32, rempty_d32, rdata_d32);
            end
        end
    endtask

    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // ---------------- stimulus ----------------
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    // one cycle with given write/read enables and fresh random data
    task automatic cyc(input bit w, input bit r);
        begin
            tick;
            winc = w; rinc = r; wdata = $urandom;
        end
    endtask

    // random cycle with probabilities in percent
    task automatic rcyc(input integer pw, input integer pr);
        begin
            tick;
            winc = (($urandom % 100) < pw);
            rinc = (($urandom % 100) < pr);
            wdata = $urandom;
        end
    endtask

    integer i, k, j;
    initial begin
        winc = 0; rinc = 0; wdata = 8'h00;
        // ---- start-up reset: a real 1 -> 0 edge at t=5, released between clock edges ----
        rst_n = 1'b1;
        #5 rst_n = 1'b0;
        cyc(1, 1); cyc(1, 0); cyc(0, 1);
        tick; winc = 1; rinc = 1; wdata = $urandom;
        #30 rst_n = 1'b1;                       // posedge+40
        // ---- just after reset: writes and reads while empty ----
        cyc(0, 0); cyc(0, 0);
        cyc(0, 1); cyc(0, 1); cyc(0, 1);        // read at empty is ignored
        cyc(1, 1);                              // simultaneous at empty: only the write takes effect
        cyc(0, 1);                              // now reads it
        cyc(0, 1);                              // empty again, read ignored
        cyc(1, 1); cyc(1, 1); cyc(1, 1);        // write+read at empty then with data
        cyc(0, 1); cyc(0, 1); cyc(0, 1); cyc(0, 1);
        // ---- fill past full (40 writes: fills depth 4, 16 and 32 and keeps writing) ----
        for (i = 0; i < 40; i = i + 1) cyc(1, 0);
        // writes while full are ignored, even with a simultaneous read (only the read takes effect)
        cyc(1, 1);
        cyc(1, 0);                              // refills the freed entry
        cyc(1, 1); cyc(1, 1);
        cyc(1, 0); cyc(1, 0); cyc(1, 0);
        // ---- drain past empty ----
        for (i = 0; i < 40; i = i + 1) cyc(0, 1);
        cyc(1, 1);
        cyc(0, 0);
        // ---- fill/drain by exactly DEPTH-1, DEPTH, DEPTH+1 entries (small FIFO depth 4 and 16) ----
        for (k = 2; k < 36; k = k + 1) begin
            for (i = 0; i < k; i = i + 1) cyc(1, 0);
            cyc(0, 0);
            for (i = 0; i < k; i = i + 1) cyc(0, 1);
            cyc(0, 0);
        end
        // ---- fill, then simultaneous traffic at full and at empty boundaries ----
        for (j = 0; j < 4; j = j + 1) begin
            for (i = 0; i < 40; i = i + 1) cyc(1, 0);
            for (i = 0; i < 12; i = i + 1) cyc(1, 1);
            for (i = 0; i < 12; i = i + 1) cyc(i % 2, 1);
            for (i = 0; i < 12; i = i + 1) cyc(1, i % 2);
            for (i = 0; i < 40; i = i + 1) cyc(0, 1);
            for (i = 0; i < 12; i = i + 1) cyc(1, 1);
            for (i = 0; i < 12; i = i + 1) cyc(1, i % 3 != 0);
        end
        // ---- random traffic with different bias ----
        for (i = 0; i < 300; i = i + 1) rcyc(50, 50);
        for (i = 0; i < 400; i = i + 1) rcyc(80, 30);
        for (i = 0; i < 400; i = i + 1) rcyc(30, 80);
        for (i = 0; i < 300; i = i + 1) rcyc(90, 90);
        for (i = 0; i < 300; i = i + 1) rcyc(100, 100);
        for (i = 0; i < 300; i = i + 1) rcyc(20, 20);
        for (i = 0; i < 400; i = i + 1) rcyc(65, 55);
        for (i = 0; i < 400; i = i + 1) rcyc(55, 65);
        // ---- mid-run asynchronous resets (rdata must keep its value; FIFO becomes empty) ----
        for (j = 0; j < 12; j = j + 1) begin
            for (i = 0; i < 20 + 3 * j; i = i + 1) rcyc(80, 20);
            // reset pulse without a clock edge inside (+45 .. +55 relative to the posedge)
            if (j % 2 == 0) begin
                tick;
                winc = $urandom; rinc = $urandom; wdata = $urandom;
                #35 rst_n = 1'b0;                // posedge+45
                #10 rst_n = 1'b1;                // posedge+55
            end else begin
                // reset spanning one or two edges with traffic
                tick;
                winc = 1; rinc = $urandom; wdata = $urandom;
                #(35 + 10 * (j % 3)) rst_n = 1'b0;
                cyc(1, 1);
                if (j % 4 == 1) cyc(1, 1);
                #(5 + 10 * (j % 7)) rst_n = 1'b1;
            end
            for (i = 0; i < 30; i = i + 1) rcyc(60, 50);
            for (i = 0; i < 20; i = i + 1) rcyc(0, 100);
        end
        for (i = 0; i < 600; i = i + 1) begin
            rcyc(45 + ((i / 100) % 4) * 10, 45 + (((i + 2) / 100) % 4) * 10);
            if (($urandom % 60) == 0) begin
                #(5 + 10 * ($urandom % 8)) rst_n = 1'b0;
                #(10 + 10 * ($urandom % 3)) rst_n = 1'b1;
            end
        end
        for (i = 0; i < 60; i = i + 1) cyc(0, 1);
        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
