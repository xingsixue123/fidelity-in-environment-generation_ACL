`timescale 1ns/1ps
// ---- provided RAM, verbatim (the designer must not define it) ----
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr  
,input [WIDTH-1:0] wdata      
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr 
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
    if(wenc)
        RAM_MEM[waddr] <= wdata;
end 

always @(posedge rclk) begin
    if(renc)
        rdata <= RAM_MEM[raddr];
end 

endmodule  

// ---- testbench ----
module tb;
    // clock: posedge at 5, 15, 25, ... (T). Stimulus and sampling use fixed offsets from T,
    // never an edge:  T+1 sample, T+2.25 glitch inputs, T+4 sample, T+6.25 final inputs,
    // T+6.75 sample, T+9 sample.
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg              rst_n = 1'b0;
    reg              winc  = 1'b0, rinc = 1'b0;
    reg        [7:0] wdata = 8'd0;
    wire             wfull_ref, rempty_ref, wfull_dut, rempty_dut;
    wire       [7:0] rdata_ref, rdata_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                     .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

    integer errors  = 0;
    integer samples = 0;
    integer seed    = 32'h4004;

    // cmp_en : state defined by the spec (reset has been seen by a clock edge); the reset style
    //          (sync/async) is left open, so nothing is compared between a reset assertion and
    //          the first clock edge that sees it.
    // rd_valid: rdata is the registered RAM output: defined after an accepted read, held until the
    //          next read; unspecified after a reset and after a read attempt on an empty FIFO.
    reg cmp_en   = 1'b0;
    reg rd_valid = 1'b0;

    // values just before the previous clock edge
    reg pre_rst = 1'bx, pre_rinc = 1'bx, pre_rempty = 1'bx;

    task chk;
        reg bad;
        begin
            if (cmp_en) begin
                samples = samples + 1;
                bad = 1'b0;
                if (wfull_dut  !== wfull_ref)  bad = 1'b1;
                if (rempty_dut !== rempty_ref) bad = 1'b1;
                if (rd_valid && (rdata_dut !== rdata_ref)) bad = 1'b1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("ERR t=%0t rst_n=%b winc=%b rinc=%b wdata=%h : wfull dut=%b ref=%b  rempty dut=%b ref=%b  rdata dut=%h ref=%h (rd_valid=%b)",
                                 $time, rst_n, winc, rinc, wdata, wfull_dut, wfull_ref, rempty_dut, rempty_ref,
                                 rdata_dut, rdata_ref, rd_valid);
                end
            end
        end
    endtask

    task post_edge;     // called at T+1: update the bookkeeping for the edge that just happened
        begin
            if (pre_rst === 1'b0) begin
                cmp_en   = 1'b1;
                rd_valid = 1'b0;
            end else if (pre_rst === 1'b1) begin
                if (pre_rinc === 1'b1 && pre_rempty === 1'b0)      rd_valid = 1'b1;
                else if (pre_rinc === 1'b1 && pre_rempty === 1'b1) rd_valid = 1'b0;
            end
        end
    endtask

    task set_rst(input v);
        begin
            if (v === 1'b0 && rst_n !== 1'b0) cmp_en = 1'b0;   // not compared until an edge has seen it
            rst_n = v;
        end
    endtask

    function [7:0] rnd8(input integer dummy);
        reg [31:0] r;
        begin r = $random(seed); rnd8 = r[15:8]; end
    endfunction

    function integer pct(input integer dummy);   // 0..99
        reg [31:0] r;
        begin r = $random(seed); pct = r % 100; end
    endfunction

    // one clock cycle
    task cyc(input wg, input rg_i, input [7:0] dg,      // glitch values at T+2.25
             input wf, input rf_i, input [7:0] df,      // final values at T+6.25 (sampled at next edge)
             input rstg, input rstf);                   // rst_n at T+2.25 / T+6.25
        begin
            @(posedge clk);
            #1;                                   // T+1
            post_edge;
            chk;
            #1.25;                                // T+2.25
            winc = wg; rinc = rg_i; wdata = dg;
            set_rst(rstg);
            #1.75 chk;                            // T+4
            #2.25;                                // T+6.25
            winc = wf; rinc = rf_i; wdata = df;
            set_rst(rstf);
            #0.5 chk;                             // T+6.75
            #2.25 chk;                            // T+9
            pre_rst = rst_n; pre_rinc = rinc; pre_rempty = rempty_ref;
        end
    endtask

    task step(input w, input r, input [7:0] d);   // no reset change, random glitch inputs
        cyc(pct(0) < 50, pct(0) < 50, rnd8(0), w, r, d, rst_n, rst_n);
    endtask
    task W(input [7:0] d); step(1'b1, 1'b0, d); endtask
    task R;                step(1'b0, 1'b1, rnd8(0)); endtask
    task WR(input [7:0] d); step(1'b1, 1'b1, d); endtask
    task I;                step(1'b0, 1'b0, rnd8(0)); endtask

    task fill(input integer n, input [7:0] base);
        integer q;
        begin for (q = 0; q < n; q = q + 1) W(base + q); end
    endtask
    task drain(input integer n);
        integer q;
        begin for (q = 0; q < n; q = q + 1) R; end
    endtask

    // reset episode: assertion cycle, (len-1) hold cycles, release cycle; at least `len` edges see rst_n low
    //   sa: assert at T+2.25 (0) or T+6.25 (1);  sr: release at T+2.25 (0) or T+6.25 (1)
    //   wa/ra: winc/rinc held during the episode and in the release cycle
    task rst_ep(input integer len, input sa, input sr, input wa, input ra);
        integer q;
        begin
            if (sa == 0) cyc(wa, ra, rnd8(0), wa, ra, rnd8(0), 1'b0, 1'b0);
            else         cyc(wa, ra, rnd8(0), wa, ra, rnd8(0), 1'b1, 1'b0);
            for (q = 1; q < len; q = q + 1) cyc(wa, ra, rnd8(0), wa, ra, rnd8(0), 1'b0, 1'b0);
            if (sr == 0) cyc(wa, ra, rnd8(0), wa, ra, rnd8(0), 1'b1, 1'b1);
            else         cyc(wa, ra, rnd8(0), wa, ra, rnd8(0), 1'b0, 1'b1);
        end
    endtask

    // random cycle with write/read probabilities (percent) and reset-episode probability (per mille)
    task rstep(input integer pw, input integer pr, input integer prst);
        reg w, r, rg, rf;
        reg [31:0] x;
        begin
            w = (pct(0) < pw);
            r = (pct(0) < pr);
            x = $random(seed);
            rg = rst_n; rf = rst_n;
            if (rst_n === 1'b1) begin
                if ((x % 1000) < prst) begin
                    if (x[20]) begin rg = 1'b0; rf = 1'b0; end   // assert at T+2.25
                    else       begin rg = 1'b1; rf = 1'b0; end   // assert at T+6.25
                end
            end else begin
                if (x[21]) begin
                    if (x[22]) begin rg = 1'b1; rf = 1'b1; end   // release at T+2.25
                    else       begin rg = 1'b0; rf = 1'b1; end   // release at T+6.25
                end
            end
            cyc(pct(0) < 50, pct(0) < 50, rnd8(0), w, r, rnd8(0), rg, rf);
        end
    endtask

    integer i, j, n, ph, len, sa, sr, wa, ra, occ;
    integer pwv [0:9];
    integer prv [0:9];

    initial begin
        pwv[0] = 50; prv[0] = 50;   pwv[1] = 80; prv[1] = 30;
        pwv[2] = 30; prv[2] = 80;   pwv[3] = 95; prv[3] = 95;
        pwv[4] = 10; prv[4] = 10;   pwv[5] = 100; prv[5] = 50;
        pwv[6] = 50; prv[6] = 100;  pwv[7] = 60; prv[7] = 55;
        pwv[8] = 55; prv[8] = 60;   pwv[9] = 100; prv[9] = 100;

        // ---- initial reset with active inputs (they must be ignored)
        cyc(1'b1, 1'b1, 8'h5A, 1'b1, 1'b1, 8'hA5, 1'b0, 1'b0);
        cyc(1'b1, 1'b1, 8'h5B, 1'b1, 1'b1, 8'hA6, 1'b0, 1'b0);
        cyc(1'b1, 1'b1, 8'h5C, 1'b1, 1'b1, 8'hA7, 1'b0, 1'b0);
        cyc(1'b0, 1'b0, 8'h00, 1'b0, 1'b0, 8'h00, 1'b1, 1'b1);   // release at T+2.25
        I; I;

        // ---- basics: single write / read, read-after-write latency, underflow, data hold
        R; R;                                  // underflow on a fresh FIFO
        W(8'h11); I; I; R; I; I;
        W(8'h22); R; I;                        // read the cycle right after the write
        W(8'h33); W(8'h44); W(8'h55); R; R; R; R; R; I;
        WR(8'h66); WR(8'h77); I;               // simultaneous on empty: only the write goes
        WR(8'h88); WR(8'h99); R; R; R; I;
        I; I;

        // ---- fill to full, overflow, drain, underflow, with several data patterns
        for (n = 0; n < 3; n = n + 1) begin
            fill(16, 8'hA0 + 8'd16 * n);
            I;
            for (i = 0; i < 6; i = i + 1) W(8'hE0 + i);        // overflow attempts (must be ignored)
            I; I;
            drain(16);
            for (i = 0; i < 5; i = i + 1) R;                   // underflow attempts
            I;
            // extra overflow attempt with winc held and later reads
            fill(16, 8'h10 + n);
            for (i = 0; i < 4; i = i + 1) step(1'b1, 1'b0, 8'hF0 + i);
            for (i = 0; i < 20; i = i + 1) step(1'b0, 1'b1, rnd8(0));
        end

        // ---- every occupancy 0..16 (and the pointer offsets it leaves behind): simultaneous r/w, then drain
        for (occ = 0; occ <= 16; occ = occ + 1) begin
            I;
            fill(occ, 8'h30 + occ);
            I;
            for (i = 0; i < 8; i = i + 1) WR(rnd8(0));
            for (i = 0; i < 3; i = i + 1) W(rnd8(0));
            for (i = 0; i < 3; i = i + 1) R;
            for (i = 0; i < 4; i = i + 1) WR(rnd8(0));
            drain(18);
        end
        // pattern: at full, alternate write/read/both, then at empty alternate
        fill(16, 8'h70);
        for (i = 0; i < 12; i = i + 1) begin W(8'hC0 + i); R; WR(8'hD0 + i); end
        drain(18);
        for (i = 0; i < 12; i = i + 1) begin R; W(8'hB0 + i); WR(8'hB8 + i); R; R; end
        drain(18);
        // one-in/one-out across many wraps
        for (i = 0; i < 90; i = i + 1) begin W(rnd8(0)); R; end
        for (i = 0; i < 90; i = i + 1) begin W(rnd8(0)); W(rnd8(0)); R; R; end

        // ---- directed reset episodes in every (occupancy, length, assert phase, release phase, activity)
        occ = 0;
        for (len = 1; len <= 3; len = len + 1)
          for (sa = 0; sa < 2; sa = sa + 1)
            for (sr = 0; sr < 2; sr = sr + 1)
              for (n = 0; n < 4; n = n + 1) begin
                case (occ % 6)
                    0: begin I; fill(16, 8'h40 + occ); end         // full
                    1: begin I; end                                // empty (rdata of an old read is stale)
                    2: begin I; fill(7, 8'h50 + occ); R; R; end    // partly filled, rdata valid
                    3: begin I; fill(15, 8'h60 + occ); end         // one short of full
                    4: begin I; fill(1, 8'h6F); end                // one entry
                    default: begin I; fill(16, 8'h90 + occ); drain(3); end
                endcase
                occ = occ + 1;
                wa = n[0]; ra = n[1];
                rst_ep(len, sa, sr, wa, ra);
                I;
                R;                                                // read right after reset: empty
                W(8'hCA); W(8'hFE); W(8'hBA); R; I; R; R; R; I;   // new data only, old data gone
                fill(16, 8'h20); W(8'hEE); R; I; drain(17);
              end

        // reset on consecutive cycles, one-cycle resets back to back
        fill(16, 8'h01);
        for (i = 0; i < 8; i = i + 1) begin
            rst_ep(1, i[0], i[1], 1'b1, 1'b1);
            WR(8'h80 + i);
            W(8'h90 + i);
        end
        drain(4);
        for (i = 0; i < 6; i = i + 1) begin
            cyc(1'b1, 1'b0, 8'hAA, 1'b1, 1'b0, 8'hAB, 1'b0, 1'b0);   // reset from T+2.25 ...
            cyc(1'b0, 1'b1, 8'h00, 1'b1, 1'b1, 8'hAC, 1'b1, 1'b1);   // ... released at T+2.25 of the next cycle
            cyc(1'b1, 1'b1, 8'h12, 1'b1, 1'b1, 8'h34 + i, 1'b1, 1'b0);   // asserted again at T+6.25
            cyc(1'b1, 1'b1, 8'h56, 1'b1, 1'b0, 8'h78, 1'b0, 1'b1);   // released at T+6.25
            R; R; I;
        end
        drain(4);

        // ---- random phases with varying write/read pressure, without and with random resets
        for (ph = 0; ph < 10; ph = ph + 1) begin
            for (n = 0; n < 500; n = n + 1) rstep(pwv[ph], prv[ph], 0);
            // make sure reset (if any) is over and keep going
            for (n = 0; n < 500; n = n + 1) rstep(pwv[(ph + 3) % 10], prv[(ph + 3) % 10], 12);
            while (rst_n !== 1'b1) rstep(50, 50, 0);
            I; I;
        end
        // phases hovering around full / empty
        for (n = 0; n < 40; n = n + 1) begin
            fill(14, rnd8(0));
            for (i = 0; i < 120; i = i + 1) rstep(55, 50, 0);
            drain(20);
            for (i = 0; i < 120; i = i + 1) rstep(50, 55, 0);
        end
        drain(20);
        I; I; I;
        #3 $finish;
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
