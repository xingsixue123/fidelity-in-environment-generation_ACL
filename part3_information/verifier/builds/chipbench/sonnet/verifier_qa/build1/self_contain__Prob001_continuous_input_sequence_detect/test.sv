// Testbench for self_contain__Prob001_continuous_input_sequence_detect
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

    localparam [7:0] PAT = 8'b0111_0001;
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
        rr;                               // release at posedge+40
        sendbits(32'h0, 3);
        // basic detections
        sendbits(PAT, 8);
        sendbits(32'h0, 4);
        sendbits(PAT, 8);
        sendbits(32'hFF, 8);
        sendbits(32'b0111000101110001, 16);          // overlapping repeated patterns
        sendbits(32'b01110001110001, 14);
        sendbits(32'b011100010111000101110001, 24);
        sendbits(32'b0111_0001_0111_0001_0001_0111_0001 , 28);
        // near misses (single flipped bit)
        for (i = 0; i < 8; i = i + 1) begin
            sendbits(PAT ^ (8'd1 << i), 8);
            sendbits(32'h0, 2);
        end
        sendbits(32'b00111000100, 11);
        sendbits(32'b1110001, 7);
        // partial pattern, synchronous reset held over a clock edge, rest of the pattern: must not match (a_tem cleared)
        sendbits(32'b0111, 4);
        a = 1'b0; ra; tick; rr;
        sendbits(32'b0001, 4);
        sendbits(32'h0, 3);
        // partial pattern, short asynchronous reset pulse between clock edges
        sendbits(32'b0111, 4);
        a = 1'b0; rglitch;
        sendbits(32'b0001, 4);
        sendbits(32'h0, 3);
        sendbits(32'b01110, 5);
        a = 1'b0; rglitch;
        sendbits(32'b001, 3);
        sendbits(32'h0, 3);
        // reset asserted while match is high (async clear of match)
        sendbits(PAT, 8);
        tick;                              // match is high now
        ra; tick; tick; rr;
        sendbits(32'h0, 2);
        sendbits(PAT, 8);
        tick;
        rglitch;                           // glitch reset while match is high
        sendbits(32'h0, 3);
        // pattern right after reset
        ra; tick; rr;
        sendbits(PAT, 8);
        sendbits(32'h0, 3);
        // random / biased
        for (n = 0; n < 500; n = n + 1) begin
            r = $urandom_range(0, 12);
            case (r)
                0, 1, 2, 3: sendbits(PAT, 8);
                4, 5, 6: sendbits(PAT ^ (8'd1 << $urandom_range(0, 7)), 8);
                7, 8: sendbits($urandom, $urandom_range(1, 12));
                9: begin                   // prefix, glitch reset, rest of the pattern
                    k = $urandom_range(1, 7);
                    sendbits(PAT >> (8-k), k);
                    a = $urandom; rglitch;
                    sendbits(PAT, 8 - k);
                end
                10: begin                  // pattern, then reset while match high
                    sendbits(PAT, 8); tick;
                    ra; repeat ($urandom_range(0, 2)) tick; rr;
                end
                11: begin                  // prefix, held reset, rest
                    k = $urandom_range(1, 7);
                    sendbits(PAT >> (8-k), k);
                    a = $urandom; ra; tick; rr;
                    sendbits(PAT, 8 - k);
                end
                default: sendbits($urandom, 20);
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
