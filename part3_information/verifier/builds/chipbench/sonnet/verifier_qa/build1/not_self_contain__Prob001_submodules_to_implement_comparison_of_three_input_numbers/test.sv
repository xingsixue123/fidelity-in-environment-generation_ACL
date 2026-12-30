// Testbench: minimum of three inputs, 2-cycle latency, active-low asynchronous reset
module tb;
    reg clk = 0;
    always #50 clk = ~clk;                 // posedge at 50+100k

    reg        rst_n;
    reg  [7:0] a, b, c;
    wire [7:0] d_ref, d_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    localparam W = 8;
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

    task automatic check;
        begin
            samples = samples + 1;
            if (differs(d_ref, d_dut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d c=%0d ref=%0d dut=%0d", $time, rst_n, a, b, c, d_ref, d_dut);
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

    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    // random inputs; nz=1 forces all three non-zero (so a stale/uncleared register shows up)
    task automatic rnd(input bit nz);
        begin
            case ($urandom % 4)
                0: begin a = $urandom; b = $urandom; c = $urandom; end
                1: begin a = $urandom; b = $urandom; c = $urandom; a[7:4] = 4'hF; end
                2: begin a = $urandom % 8; b = $urandom % 8; c = $urandom % 8; end
                default: begin a = $urandom; b = a; c = $urandom; end
            endcase
            if (nz) begin
                if (a == 0) a = 8'd1 + ($urandom % 200);
                if (b == 0) b = 8'd1 + ($urandom % 200);
                if (c == 0) c = 8'd1 + ($urandom % 200);
            end
        end
    endtask

    integer k, j;
    initial begin
        // ---- start-up reset: asserted for real (1 -> 0) at t=5, released between edges ----
        a = 8'd9; b = 8'd5; c = 8'd7;
        rst_n = 1'b1;
        #5 rst_n = 1'b0;
        tick; rnd(1);
        tick; rnd(1);
        tick; rnd(1);
        #30 rst_n = 1'b1;                  // posedge+40: released between edges
        // ---- ordering of the minimum: all 6 permutations, then directed values ----
        tick; a = 8'd10; b = 8'd20; c = 8'd30;
        tick; a = 8'd10; b = 8'd30; c = 8'd20;
        tick; a = 8'd20; b = 8'd10; c = 8'd30;
        tick; a = 8'd20; b = 8'd30; c = 8'd10;
        tick; a = 8'd30; b = 8'd10; c = 8'd20;
        tick; a = 8'd30; b = 8'd20; c = 8'd10;
        tick; a = 8'd255; b = 8'd255; c = 8'd255;
        tick; a = 8'd0; b = 8'd255; c = 8'd255;
        tick; a = 8'd255; b = 8'd0; c = 8'd255;
        tick; a = 8'd255; b = 8'd255; c = 8'd0;
        tick; a = 8'd128; b = 8'd127; c = 8'd129;
        tick; a = 8'd127; b = 8'd128; c = 8'd126;
        tick; a = 8'd1; b = 8'd2; c = 8'd1;
        tick; a = 8'd77; b = 8'd77; c = 8'd77;
        // ---- random run ----
        for (k = 0; k < 400; k = k + 1) begin
            tick; rnd(0);
        end
        // ---- reset pulses with NO clock edge inside (asynchronous clear must act immediately) ----
        for (j = 0; j < 6; j = j + 1) begin
            tick; rnd(1);
            tick; rnd(1);
            tick; rnd(1);
            tick; rnd(1);
            #30 rst_n = 1'b0;              // posedge+40
            #20 rst_n = 1'b1;              // posedge+60 (before the +70 sample, no edge in between)
            tick; rnd(1);
            tick; rnd(1);
            tick; rnd(1);
        end
        // ---- longer resets spanning edges, released at different phases ----
        for (j = 0; j < 8; j = j + 1) begin
            repeat (4) begin tick; rnd(1); end
            #(35 + 10 * (j % 6)) rst_n = 1'b0;   // asserted at posedge+45 .. +95 (never on a sampling instant)
            repeat (1 + (j % 3)) begin tick; rnd(1); end
            // release at posedge+15 .. +95 (odd phases, never on a sampling instant)
            #(5 + 10 * (j % 9)) rst_n = 1'b1;
            repeat (6) begin tick; rnd(1); end
        end
        // ---- random run with occasional random resets ----
        for (k = 0; k < 600; k = k + 1) begin
            tick; rnd(($urandom % 3) == 0);
            if (($urandom % 25) == 0) begin
                #(5 + 10 * ($urandom % 8)) rst_n = 1'b0;    // posedge+15 .. +85
                #(10 + 10 * ($urandom % 3)) rst_n = 1'b1;
            end
        end
        tick; tick; tick; tick;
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
