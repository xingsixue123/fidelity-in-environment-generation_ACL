`timescale 1ns/1ps
// Testbench for the divider.  Inputs are applied at the falling clock edge (with optional short glitch
// pulses mid-cycle that never span a rising edge).  ready_o / result_o of RefModule and TopModule are
// compared at 4 points of every cycle (+2, +11, +14, +19 after the rising edge).
// The stimulus never asserts annul_i in situations where the prompt does not say what happens:
//   - while idle together with start_i=1, on the result edge or later (ready phase), or during the
//     two-edge zero-divisor sequence.  (annul_i is only asserted at edges 1..33 after the start edge of
//     a non-zero-divisor division, or while idle with start_i=0.)
module tb;
    reg clk = 1'b0;
    always #10 clk = ~clk;          // period 20, rising edges at 10, 30, ...

    reg         rst = 1'b1;
    reg         signed_div_i = 1'b0;
    reg  [31:0] opdata1_i = 32'd0;
    reg  [31:0] opdata2_i = 32'd0;
    reg         start_i = 1'b0;
    reg         annul_i = 1'b0;

    wire [63:0] result_ref, result_dut;
    wire        ready_ref, ready_dut;

    RefModule good1 (
        .clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
        .start_i(start_i), .annul_i(annul_i), .result_o(result_ref), .ready_o(ready_ref));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
        .start_i(start_i), .annul_i(annul_i), .result_o(result_dut), .ready_o(ready_dut));

    integer errors  = 0;
    integer samples = 0;
    reg     armed = 1'b0;           // set once the first reset edge has been seen
    integer ready_cnt = 0;          // statistics (printed as hint only)

    task cmp;
        begin
            if (armed) begin
                samples = samples + 1;
                if (ready_dut !== ready_ref || result_dut !== result_ref) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b start=%b annul=%b sg=%b a=%h b=%h ready(dut/ref)=%b/%b result(dut/ref)=%h/%h",
                                 $time, rst, start_i, annul_i, signed_div_i, opdata1_i, opdata2_i,
                                 ready_dut, ready_ref, result_dut, result_ref);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        if (rst === 1'b1) armed = 1'b1;
        if (ready_ref === 1'b1) ready_cnt = ready_cnt + 1;
        #2  cmp;     // +2
        #9  cmp;     // +11
        #3  cmp;     // +14
        #5  cmp;     // +19
    end

    // ------------------------------------------------------------------ helpers
    integer seed = 32'h5EED1234;

    function [31:0] rnd_val;
        input integer dummy;
        integer k;
        reg [31:0] r;
        begin
            k = $random(seed) & 31;
            r = $random(seed);
            case (k)
                0:  rnd_val = 32'd0;
                1:  rnd_val = 32'd1;
                2:  rnd_val = 32'hFFFFFFFF;
                3:  rnd_val = 32'h80000000;
                4:  rnd_val = 32'h7FFFFFFF;
                5:  rnd_val = 32'h80000001;
                6:  rnd_val = 32'd2;
                7:  rnd_val = 32'hFFFFFFFE;
                8:  rnd_val = r & 32'h0000000F;
                9:  rnd_val = r & 32'h000000FF;
                10: rnd_val = r & 32'h0000FFFF;
                11: rnd_val = r >> (r[4:0]);
                12: rnd_val = -(r >> (r[4:0]));
                13: rnd_val = 32'd1 << (r[4:0]);
                14: rnd_val = -(32'd1 << (r[4:0]));
                15: rnd_val = (32'd1 << (r[4:0])) - 1;
                16: rnd_val = (32'd1 << (r[4:0])) + 1;
                default: rnd_val = r;
            endcase
        end
    endfunction

    // may annul_i be asserted at the coming edge?  (only where the prompt defines the behaviour)
    function annul_ok;
        input s;   // start_i value driven for the coming edge
        begin
            annul_ok = 1'b0;
            if (good1.mode === 2'd1 && good1.dz === 1'b0 && (good1.age + 6'd1) >= 6'd1 && (good1.age + 6'd1) <= 6'd33)
                annul_ok = 1'b1;
            else if (good1.mode === 2'd0 && s === 1'b0)
                annul_ok = 1'b1;
        end
    endfunction

    // drive one cycle (inputs are applied at the falling edge); gl selects an optional mid-cycle glitch
    task cyc;
        input r;
        input s;
        input an;
        input integer gl;
        reg [31:0] sv1, sv2;
        reg        svs;
        begin
            rst = r; start_i = s; annul_i = an;
            if (gl != 0) begin
                sv1 = opdata1_i; sv2 = opdata2_i; svs = signed_div_i;
                #2;
                case (gl)
                    1: rst = ~r;
                    2: start_i = ~s;
                    3: annul_i = ~an;
                    4: begin opdata1_i = ~opdata1_i; opdata2_i = ~opdata2_i; signed_div_i = ~signed_div_i; end
                    5: begin rst = ~r; start_i = ~s; annul_i = ~an; opdata1_i = ~opdata1_i; signed_div_i = ~signed_div_i; end
                endcase
                #3;
                rst = r; start_i = s; annul_i = an;
                opdata1_i = sv1; opdata2_i = sv2; signed_div_i = svs;
            end
            @(negedge clk);
        end
    endtask

    task go_idle;
        integer guard;
        begin
            guard = 0;
            while (good1.mode !== 2'd0 && guard < 100) begin
                opdata1_i = rnd_val(0); opdata2_i = rnd_val(0); signed_div_i = $random(seed);
                cyc(1'b0, 1'b0, 1'b0, 0);
                guard = guard + 1;
            end
        end
    endtask

    // One division "transaction".  Edge index n=0 is the edge that samples start_i=1 while idle.
    //  opchg bit0: operands re-randomised at random edges 1..32
    //        bit1: operands and signed_div_i re-randomised for edge 33 (the edge before ready_o rises)
    //        bit2: operands re-randomised at random edges >= 34
    //  sd_at/sd_len: start_i forced low for edges sd_at .. sd_at+sd_len-1 (sd_at=0: never)
    //  an_at: annul_i requested at edge n=an_at (only asserted if defined by the prompt)
    //  rs_at/rs_len: rst asserted for edges rs_at .. rs_at+rs_len-1
    //  hold: number of extra edges after the result edge with start_i=1; gap: idle edges afterwards
    //  gl: glitch probability knob (0 none, k: ~1/k of the cycles)
    task div_op;
        input [31:0] a;
        input [31:0] b;
        input        sg;
        input integer opchg;
        input integer sd_at;
        input integer sd_len;
        input integer an_at;
        input integer rs_at;
        input integer rs_len;
        input integer hold;
        input integer gap;
        input integer gl;
        integer n, tready, glsel, g;
        reg s, an, r, done;
        reg [31:0] x1, x2;
        begin
            go_idle;
            n = 0; done = 1'b0;
            tready = (b == 32'd0) ? 2 : 34;
            while (!done) begin
                // ---- operands for edge n
                if (n == 0) begin
                    opdata1_i = a; opdata2_i = b; signed_div_i = sg;
                end else if (n == 33) begin
                    if (opchg & 2) begin
                        case ($random(seed) & 7)
                            0: begin opdata1_i = a;  opdata2_i = b;  signed_div_i = ~sg; end
                            1: begin opdata1_i = ~a; opdata2_i = b;  signed_div_i = sg;  end
                            2: begin opdata1_i = a;  opdata2_i = ~b; signed_div_i = sg;  end
                            3: begin opdata1_i = ~a; opdata2_i = ~b; signed_div_i = sg;  end
                            4: begin opdata1_i = {~a[31], a[30:0]}; opdata2_i = b; signed_div_i = sg; end
                            5: begin opdata1_i = a; opdata2_i = {~b[31], b[30:0]}; signed_div_i = sg; end
                            6: begin opdata1_i = rnd_val(0); opdata2_i = rnd_val(0); signed_div_i = $random(seed); end
                            default: begin opdata1_i = {~a[31], a[30:0]}; opdata2_i = {~b[31], b[30:0]}; signed_div_i = ~sg; end
                        endcase
                    end else begin
                        opdata1_i = a; opdata2_i = b; signed_div_i = sg;
                    end
                end else if (n < 33) begin
                    if ((opchg & 1) && (($random(seed) & 1) == 1)) begin
                        opdata1_i = rnd_val(0); opdata2_i = rnd_val(0); signed_div_i = $random(seed);
                    end
                end else begin
                    if ((opchg & 4) && (($random(seed) & 1) == 1)) begin
                        opdata1_i = rnd_val(0); opdata2_i = rnd_val(0); signed_div_i = $random(seed);
                    end
                end
                // ---- start_i
                if (n == 0) s = 1'b1;
                else begin
                    s = (n <= tready + hold) ? 1'b1 : 1'b0;
                    if (sd_at != 0 && n >= sd_at && n < sd_at + sd_len) s = 1'b0;
                end
                // ---- annul_i / rst
                an = 1'b0;
                if (an_at != 0 && n == an_at && n != 0) an = annul_ok(s);
                r = (rs_at != 0 && n >= rs_at && n < rs_at + rs_len) ? 1'b1 : 1'b0;
                glsel = 0;
                if (gl != 0 && (($random(seed) & 32'h7FFFFFFF) % gl) == 0) glsel = 1 + (($random(seed) & 32'h7FFFFFFF) % 5);
                cyc(r, s, an, glsel);
                n = n + 1;
                if (good1.mode === 2'd0) done = 1'b1;
                if (n > 80) done = 1'b1;
            end
            for (g = 0; g < gap; g = g + 1) begin
                opdata1_i = rnd_val(0); opdata2_i = rnd_val(0); signed_div_i = $random(seed);
                cyc(1'b0, 1'b0, 1'b0, 0);
            end
        end
    endtask

    // free-running random cycles (state-aware only for the annul_i restriction)
    task free_run;
        input integer cycles;
        integer c, k;
        reg s, an, r;
        begin
            for (c = 0; c < cycles; c = c + 1) begin
                k = $random(seed) & 32'h7FFFFFFF;
                if ((k % 3) == 0) begin
                    opdata1_i = rnd_val(0); opdata2_i = rnd_val(0); signed_div_i = $random(seed);
                end
                k = $random(seed) & 32'h7FFFFFFF;
                if (good1.mode === 2'd0) s = ((k % 4) != 0);
                else if (good1.mode === 2'd1) s = ((k % 12) != 0);
                else s = ((k % 8) != 0);
                k = $random(seed) & 32'h7FFFFFFF;
                r = ((k % 150) == 0);
                k = $random(seed) & 32'h7FFFFFFF;
                an = 1'b0;
                if ((k % 9) == 0) an = annul_ok(s);
                k = $random(seed) & 32'h7FFFFFFF;
                cyc(r, s, an, ((k % 20) == 0) ? (1 + (k % 5)) : 0);
            end
        end
    endtask

    // ------------------------------------------------------------------ stimulus
    reg [31:0] vals [0:25];
    integer i, j, m, kk;
    reg [31:0] ra, rb;
    integer o_opchg, o_sdat, o_sdlen, o_anat, o_rsat, o_rslen, o_hold, o_gap;

    initial begin
        vals[0]  = 32'd0;          vals[1]  = 32'd1;          vals[2]  = 32'd2;          vals[3]  = 32'd3;
        vals[4]  = 32'd7;          vals[5]  = 32'd10;         vals[6]  = 32'd100;        vals[7]  = 32'h0000FFFF;
        vals[8]  = 32'h00010000;   vals[9]  = 32'h12345678;   vals[10] = 32'h7FFFFFFF;   vals[11] = 32'h80000000;
        vals[12] = 32'h80000001;   vals[13] = 32'hFFFFFFFF;   vals[14] = 32'hFFFFFFFE;   vals[15] = 32'hFFFFFFF9;
        vals[16] = 32'hFFFFFFF6;   vals[17] = 32'hFFFF0000;   vals[18] = 32'h40000000;   vals[19] = 32'hC0000000;
        vals[20] = 32'hDEADBEEF;   vals[21] = 32'h00000031;   vals[22] = 32'h7FFFFFFE;   vals[23] = 32'h55555555;
        vals[24] = 32'hAAAAAAAA;   vals[25] = 32'h00000100;

        @(negedge clk);
        // ---- power-up reset with garbage on the other inputs
        opdata1_i = 32'h12345678; opdata2_i = 32'h00000007; signed_div_i = 1'b0;
        cyc(1'b1, 1'b1, 1'b1, 0);
        cyc(1'b1, 1'b0, 1'b0, 0);
        cyc(1'b1, 1'b1, 1'b0, 0);
        // idle with start_i low for a while (ready_o/result_o must be 0)
        for (i = 0; i < 4; i = i + 1) cyc(1'b0, 1'b0, 1'b0, 0);

        // ---- plain operations, every pair of interesting values, unsigned and signed
        for (m = 0; m < 2; m = m + 1)
            for (i = 0; i < 26; i = i + 1)
                for (j = 0; j < 26; j = j + 1)
                    div_op(vals[i], vals[j], m[0], 0, 0, 0, 0, 0, 0, (i + j) % 3, (i * j) % 2, 0);

        // ---- timing scans (non-zero and zero divisor, signed with negative dividend)
        for (m = 0; m < 4; m = m + 1) begin
            case (m)
                0: begin ra = 32'd1000003;  rb = 32'd37;      end
                1: begin ra = 32'hFFFF8000; rb = 32'd37;      end   // negative dividend (signed)
                2: begin ra = 32'h80000000; rb = 32'hFFFFFFFF; end
                default: begin ra = 32'd12345; rb = 32'd0; end
            endcase
            // start_i dropped for one edge / for a long time
            for (i = 1; i <= 38; i = i + 1) begin
                div_op(ra, rb, m[0], 0, i, 1, 0, 0, 0, 3, 0, 0);
                div_op(ra, rb, 1'b1,  0, i, 40, 0, 0, 0, 1, 1, 0);
                div_op(ra, rb, 1'b0,  0, i, 2, 0, 0, 0, 2, 0, 0);
            end
            // annul at every edge (start_i held -> restarts immediately after the abort)
            for (i = 1; i <= 36; i = i + 1) begin
                div_op(ra, rb, m[0], 0, 0, 0, i, 0, 0, 2, 0, 0);
                div_op(ra, rb, 1'b1, 0, i, 1, i, 0, 0, 1, 1, 0);
            end
            // reset at every edge
            for (i = 1; i <= 38; i = i + 1) begin
                div_op(ra, rb, m[0], 0, 0, 0, 0, i, 1, 2, 0, 0);
                div_op(ra, rb, 1'b1, 0, 0, 0, 0, i, 2, 1, 1, 0);
            end
            // operand changes in every combination
            for (i = 0; i < 8; i = i + 1)
                for (j = 0; j < 6; j = j + 1)
                    div_op(ra, rb, j[0], i, 0, 0, 0, 0, 0, 3, 0, 0);
        end
        // abort followed immediately by a new operation with different operands
        for (i = 1; i <= 33; i = i + 3) begin
            div_op(32'd100, 32'd7, 1'b0, 0, 0, 0, i, 0, 0, 0, 0, 0);
            div_op(32'd5000, 32'd13, 1'b0, 0, 0, 0, 0, 0, 0, 0, 0, 0);
        end
        // 0x80000000 / -1 variants with a sign flip at the last moment
        for (i = 0; i < 40; i = i + 1)
            div_op(32'h80000000, 32'hFFFFFFFF, 1'b1, 2, 0, 0, 0, 0, 0, 1, 0, 0);

        // ---- random transactions
        for (m = 0; m < 1800; m = m + 1) begin
            kk = $random(seed) & 32'h7FFFFFFF;
            ra = rnd_val(0); rb = rnd_val(0);
            if ((kk % 11) == 0) rb = 32'd0;
            o_opchg = (($random(seed) & 3) == 0) ? ($random(seed) & 7) : 0;
            o_sdat = 0; o_sdlen = 0; o_anat = 0; o_rsat = 0; o_rslen = 0;
            if ((($random(seed) & 32'h7FFFFFFF) % 4) == 0) begin
                o_sdat = 1 + (($random(seed) & 32'h7FFFFFFF) % 37);
                o_sdlen = ((($random(seed) & 32'h7FFFFFFF) % 6) == 0) ? 45 : 1 + (($random(seed) & 32'h7FFFFFFF) % 3);
            end
            if ((($random(seed) & 32'h7FFFFFFF) % 5) == 0) o_anat = 1 + (($random(seed) & 32'h7FFFFFFF) % 35);
            if ((($random(seed) & 32'h7FFFFFFF) % 12) == 0) begin
                o_rsat = 1 + (($random(seed) & 32'h7FFFFFFF) % 38);
                o_rslen = 1 + (($random(seed) & 32'h7FFFFFFF) % 2);
            end
            o_hold = ($random(seed) & 32'h7FFFFFFF) % 4;
            o_gap  = ((($random(seed) & 32'h7FFFFFFF) % 3) == 0) ? 1 + (($random(seed) & 32'h7FFFFFFF) % 2) : 0;
            div_op(ra, rb, $random(seed), o_opchg, o_sdat, o_sdlen, o_anat, o_rsat, o_rslen, o_hold, o_gap, 12);
        end

        // ---- free-running random cycles
        free_run(16000);
        go_idle;
        cyc(1'b0, 1'b0, 1'b0, 0);
        cyc(1'b0, 1'b0, 1'b0, 0);
        #5;
        $finish;
    end

    final begin
        $display("Hint: ready cycles seen = %0d", ready_cnt);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #400000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
