// Testbench for self_contain__Prob003_non-overlapping_sequence_detect
module tb;
    // ---------------- clock: period 100, posedge at 50+100k ----------------
    reg clk = 0;
    always #50 clk = ~clk;

    // ---------------- DUT / reference signals ----------------
    reg  rst_n;
    reg  data;
    wire match_ref, match_dut;
    wire not_match_ref, not_match_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref)
    );
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut)
    );

    // ---------------- comparison ----------------
    localparam W = 2;
    wire [W-1:0] rv = {match_ref, not_match_ref};
    wire [W-1:0] dv = {match_dut, not_match_dut};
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

    localparam [5:0] PAT = 6'b011100;
    // send cnt bits of v, MSB first, one per clock (bit set now, sampled at the next posedge)
    task automatic sendbits(input [31:0] v, input integer cnt);
        integer q;
        begin
            for (q = cnt-1; q >= 0; q = q - 1) begin data = v[q]; tick; end
        end
    endtask

    initial begin

        rst_n = 1'b1; data = 1'b0;
        #10 rst_n = 1'b0;
        tick; tick;
        rr;
        // plain groups
        sendbits(PAT, 6);
        sendbits(PAT, 6);
        sendbits(32'h0, 6);
        sendbits(PAT, 6);
        sendbits(32'h3F, 6);
        // all 64 group values in sequence (each value as one aligned group)
        for (i = 0; i < 64; i = i + 1) sendbits(i, 6);
        for (i = 63; i >= 0; i = i - 1) sendbits(i, 6);
        // matching group with every single-bit flip
        for (i = 0; i < 6; i = i + 1) begin
            sendbits(PAT ^ (6'd1 << i), 6);
            sendbits(PAT, 6);
        end
        // shifted / overlapping looking streams: 0 011100 11 011100 ...
        sendbits(32'b0_011100_11_011100_1_011100, 22);
        sendbits(32'b011100011100011100, 18);
        sendbits(32'b0011100_0011100_0011100, 21);
        // partial group, reset held over an edge, new group starts at release
        sendbits(32'b011, 3);
        data = 1'b0; ra; tick; rr;
        sendbits(32'b011100, 6);
        sendbits(32'b01, 2);
        data = 1'b1; ra; tick; tick; rr;
        sendbits(32'b011100, 6);
        sendbits(PAT, 6);
        // partial group followed by a short async reset pulse (no clock edge while reset low)
        sendbits(32'b0111, 4);
        data = 1'b0; rglitch;
        sendbits(32'b011100, 6);
        sendbits(32'b1, 1);
        data = 1'b1; rglitch;
        sendbits(32'b011100, 6);
        sendbits(32'b011100, 6);
        // reset while match / not_match are high
        sendbits(PAT, 6);
        ra; tick; tick; rr;
        sendbits(PAT, 6);
        sendbits(PAT, 6);
        rglitch;
        sendbits(32'b111111, 6);
        rglitch;
        sendbits(PAT, 6);
        sendbits(32'b000001, 6);
        ra; tick; rr;
        sendbits(PAT, 6);
        // random / biased
        for (n = 0; n < 700; n = n + 1) begin
            r = $urandom_range(0, 11);
            case (r)
                0, 1, 2, 3: sendbits(PAT, 6);
                4, 5, 6: sendbits(PAT ^ (6'd1 << $urandom_range(0, 5)), 6);
                7, 8: sendbits($urandom, 6);
                9: begin                   // partial group then glitch reset
                    k = $urandom_range(1, 5);
                    sendbits(PAT >> (6-k), k);
                    data = $urandom; rglitch;
                end
                10: begin                  // partial group then held reset
                    k = $urandom_range(1, 5);
                    sendbits(PAT >> (6-k), k);
                    data = $urandom; ra; repeat ($urandom_range(1, 2)) tick; rr;
                end
                default: begin             // full group then reset (outputs high)
                    sendbits($urandom_range(0, 1) ? PAT : $urandom, 6);
                    if ($urandom_range(0, 1)) begin ra; repeat ($urandom_range(0, 2)) tick; rr; end
                    else rglitch;
                end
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
