// Testbench for self_contain__Prob002_extraneous_items_sequence_detect
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  rst_n;
    reg  a;
    wire match_ref, match_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_ref)
    );
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .match(match_dut)
    );

    // ---------------- comparison ----------------
    localparam W = 1;
    wire [W-1:0] rv = {match_ref};
    wire [W-1:0] dv = {match_dut};
    integer errors  = 0;
    integer samples = 0;

    // bit i is checked when care[i]=1 and the reference bit is not X (an X in the reference matches anything);
    // a Z in the reference must be matched by Z.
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
            if (differs(rv, dv, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t ref=%h dut=%h", $time, rv, dv);
            end
        end
    endtask

    // Sampling points per clock cycle (posedge at 50+100k): posedge+20, negedge+20, next posedge-10.
    initial begin
        #40 check;                       // just before the first posedge
        forever begin
            #30 check;                   // posedge + 20
            #50 check;                   // negedge + 20
            #20 check;                   // next posedge - 10
        end
    end

    // ---------------- stimulus helpers (inputs change 10 after posedge) ----------------
    task automatic tick;                 // advance to the next posedge + 10
        begin
            @(posedge clk);
            #10;
        end
    endtask
    task automatic ra;                   // call at posedge+10: assert reset asynchronously at posedge+40
        begin #30; rst_n = 1'b0; end
    endtask
    task automatic rr;                   // call at posedge+10: release reset at posedge+40
        begin #30; rst_n = 1'b1; end
    endtask
    task automatic rglitch;              // call at posedge+10: reset low from posedge+40 to posedge+80 (no clock edge inside)
        begin #30; rst_n = 1'b0; #40; rst_n = 1'b1; end
    endtask

    integer i, j, k, n, r;
    reg [127:0] tmp;

    function automatic [8:0] mkpat(input [2:0] mid);
        mkpat = {3'b011, mid, 3'b110};
    endfunction
    // send cnt bits of v, MSB first, one per clock (bit set now, sampled at the next posedge)
    task automatic sendbits(input [31:0] v, input integer cnt);
        integer q;
        begin
            for (q = cnt-1; q >= 0; q = q - 1) begin a = v[q]; tick; end
        end
    endtask

    initial begin

        rst_n = 1'b1; a = 1'b0;
        #10 rst_n = 1'b0;                 // asynchronous reset before the first clock edge
        tick; tick;
        rr;
        sendbits(32'h0, 3);
        // every middle value
        for (i = 0; i < 8; i = i + 1) begin
            sendbits(mkpat(i), 9);
            sendbits(32'h0, 3);
        end
        sendbits(32'h1FF, 9);
        // back-to-back / overlapping occurrences
        sendbits({mkpat(3'b011), mkpat(3'b110)}, 18);
        sendbits(32'b011011110, 9);          // 011 011 110
        sendbits(32'b0110110110, 10);
        sendbits(32'b01101111011011110, 17);
        sendbits(32'b0110001100110001100110, 22);
        sendbits(32'h0, 4);
        // near misses: single flipped bit in the fixed positions and in the middle
        for (i = 0; i < 9; i = i + 1) begin
            sendbits(mkpat(i[2:0] ^ 3'b101) ^ (9'd1 << i), 9);
            sendbits(32'h0, 3);
        end
        // pattern prefix, reset held across edges, then the rest: must not match (shift register cleared)
        sendbits({3'b011, 3'b101}, 6);
        a = 1'b0; ra; tick; rr;
        sendbits(32'b110, 3);
        sendbits(32'h0, 4);
        // same with a glitch reset (no clock edge while reset is low)
        sendbits({3'b011, 3'b101}, 6);
        a = 1'b0; rglitch;
        sendbits(32'b110, 3);
        sendbits(32'h0, 4);
        sendbits({3'b011, 3'b111, 2'b11}, 8);
        a = 1'b0; rglitch;
        sendbits(32'b0, 1);
        sendbits(32'h0, 4);
        // reset while match is high (async clear of the registered halves)
        sendbits(mkpat(3'b010), 9);
        tick;
        ra; tick; tick; rr;
        sendbits(32'h0, 3);
        sendbits(mkpat(3'b100), 9);
        tick;
        rglitch;
        sendbits(32'h0, 3);
        // reset right before the pattern, pattern straight after
        ra; tick; rr;
        sendbits(mkpat(3'b001), 9);
        sendbits(32'h0, 3);
        // random / biased
        for (n = 0; n < 700; n = n + 1) begin
            r = $urandom_range(0, 12);
            case (r)
                0, 1, 2, 3: sendbits(mkpat($urandom), 9);
                4, 5, 6: sendbits(mkpat($urandom) ^ (9'd1 << $urandom_range(0, 8)), 9);
                7, 8: sendbits($urandom, $urandom_range(1, 12));
                9: begin
                    k = $urandom_range(1, 8);
                    sendbits(mkpat($urandom) >> (9-k), k);
                    a = $urandom; rglitch;
                    sendbits(mkpat($urandom), 9 - k);
                end
                10: begin
                    sendbits(mkpat($urandom), 9); tick;
                    ra; repeat ($urandom_range(0, 2)) tick; rr;
                end
                11: begin
                    k = $urandom_range(1, 8);
                    sendbits(mkpat($urandom) >> (9-k), k);
                    a = $urandom; ra; tick; rr;
                    sendbits(mkpat($urandom), 9 - k);
                end
                default: sendbits($urandom, 24);
            endcase
        end

        tick; tick; tick;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
