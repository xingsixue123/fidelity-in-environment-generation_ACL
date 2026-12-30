`timescale 1ns/1ps
// Combinational pipeline controller (the interface has no clock). Two vectors per clock period (inputs change 1ns after
// posedge / 1ns after negedge); all outputs compared 1ns and 2ns after each change and at posedge+4 / posedge+9.
// new_pc is not compared when rst=0 and excepttype_i is non-zero but not one of the six listed codes (unspecified);
// flush/stall are always compared.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg         rst;
    reg  [31:0] excepttype_i, cp0_epc_i;
    reg         sif, sid, sex, smem;
    wire [31:0] npc_ref, npc_dut;
    wire        fl_ref, fl_dut;
    wire [5:0]  st_ref, st_dut;

    RefModule ref_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(sif),
        .stallreq_from_id(sid), .stallreq_from_ex(sex), .stallreq_from_mem(smem), .new_pc(npc_ref), .flush(fl_ref), .stall(st_ref));
    TopModule dut_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(sif),
        .stallreq_from_id(sid), .stallreq_from_ex(sex), .stallreq_from_mem(smem), .new_pc(npc_dut), .flush(fl_dut), .stall(st_dut));

    function automatic listed(input [31:0] e);
        listed = (e === 32'h1) || (e === 32'h8) || (e === 32'ha) || (e === 32'hd) || (e === 32'hc) || (e === 32'he);
    endfunction

    integer errors = 0, samples = 0;
    reg bad;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            bad = 0;
            if ({fl_ref, st_ref} !== {fl_dut, st_dut}) bad = 1;
            if ((rst || excepttype_i == 32'd0 || listed(excepttype_i)) && npc_ref !== npc_dut) bad = 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b ref={pc=%h fl=%b st=%b} dut={pc=%h fl=%b st=%b}",
                    $time, tag, rst, excepttype_i, cp0_epc_i, sif, sid, sex, smem, npc_ref, fl_ref, st_ref, npc_dut, fl_dut, st_dut);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    reg phase = 0;
    task automatic vec(input r, input [31:0] e, input [31:0] epc, input [3:0] q);   // q = {mem,ex,id,if}
        begin
            if (!phase) begin @(posedge clk); end else begin @(negedge clk); end
            phase = ~phase;
            #1 rst = r; excepttype_i = e; cp0_epc_i = epc; {smem, sex, sid, sif} = q;
            #1 check(3);
            #1 check(4);
        end
    endtask

    localparam NE = 40;
    reg [31:0] ev [0:NE-1];
    reg [31:0] pv [0:5];
    integer i, j, k, m, n;
    reg [31:0] e_, epc_;

    function automatic [31:0] rnd_exc(input integer kind);
        reg [31:0] v;
        begin
            v = $urandom;
            case (kind % 8)
                0, 1: rnd_exc = ev[v % NE];
                2: rnd_exc = 32'd0;
                3: rnd_exc = v;                                  // random wide value
                4: rnd_exc = {28'd0, v[3:0]};                    // 0..15
                5: rnd_exc = ev[v % 7];                          // zero or one of the six listed codes
                6: rnd_exc = ev[1 + (v % 6)] ^ (32'h1 << (v[11:7] % 32));   // listed code with one flipped bit
                default: rnd_exc = ev[1 + (v % 6)];
            endcase
        end
    endfunction

    initial begin
        ev[0] = 32'h0000_0000;
        ev[1] = 32'h0000_0001; ev[2] = 32'h0000_0008; ev[3] = 32'h0000_000a; ev[4] = 32'h0000_000d;
        ev[5] = 32'h0000_000c; ev[6] = 32'h0000_000e;
        ev[7] = 32'h0000_0002; ev[8] = 32'h0000_0003; ev[9] = 32'h0000_0004; ev[10] = 32'h0000_0005;
        ev[11] = 32'h0000_0006; ev[12] = 32'h0000_0007; ev[13] = 32'h0000_0009; ev[14] = 32'h0000_000b;
        ev[15] = 32'h0000_000f; ev[16] = 32'h0000_0010; ev[17] = 32'h0000_0011; ev[18] = 32'h0000_0020;
        ev[19] = 32'h0000_0040; ev[20] = 32'h0000_0080; ev[21] = 32'h0000_0100; ev[22] = 32'h0000_0101;
        ev[23] = 32'h0000_0108; ev[24] = 32'h0000_010e; ev[25] = 32'h0001_0000; ev[26] = 32'h0001_0001;
        ev[27] = 32'h0100_0000; ev[28] = 32'h0100_000c; ev[29] = 32'h8000_0000; ev[30] = 32'h8000_0001;
        ev[31] = 32'h8000_000e; ev[32] = 32'hFFFF_FFFF; ev[33] = 32'hFFFF_FFF8; ev[34] = 32'h0000_ff0e;
        ev[35] = 32'h0000_001a; ev[36] = 32'h0000_002d; ev[37] = 32'h4000_0001; ev[38] = 32'h0000_0018; ev[39] = 32'h0000_00ce;
        pv[0] = 32'h0000_0000; pv[1] = 32'hFFFF_FFFF; pv[2] = 32'h0000_0020; pv[3] = 32'h0000_0040;
        pv[4] = 32'h8000_0000; pv[5] = 32'hDEAD_BEE0;
        rst = 1; excepttype_i = 0; cp0_epc_i = 0; {smem, sex, sid, sif} = 4'b0;
        @(posedge clk);

        // 1) exhaustive: rst x 16 stall-request patterns x all exception codes x epc corners
        for (m = 0; m < 2; m = m + 1)
            for (i = 0; i < NE; i = i + 1)
                for (j = 0; j < 16; j = j + 1)
                    for (k = 0; k < 6; k = k + 1)
                        vec(m[0], ev[i], (k == 5) ? $urandom : pv[k], j[3:0]);

        // 2) all 16 stall patterns, no exception, rst=0, walked in several orders (and every ordered pair)
        for (i = 0; i < 16; i = i + 1) vec(0, 0, $urandom, i[3:0]);
        for (i = 15; i >= 0; i = i - 1) vec(0, 0, $urandom, i[3:0]);
        for (i = 0; i < 16; i = i + 1)
            for (j = 0; j < 16; j = j + 1) begin vec(0, 0, 32'h0, i[3:0]); vec(0, 0, 32'h0, j[3:0]); end
        // 3) every ordered pair of exception codes (no state may be kept between vectors); stall requests random
        for (i = 0; i < NE; i = i + 1)
            for (j = 0; j < NE; j = j + 1) begin
                vec($urandom % 8 == 0, ev[i], $urandom, $urandom);
                vec($urandom % 8 == 0, ev[j], $urandom, $urandom);
            end
        // 4) ERET follows cp0_epc_i combinationally; exception <-> stall transitions
        for (i = 0; i < 200; i = i + 1) begin
            e_ = ev[6]; epc_ = $urandom;
            vec(0, e_, epc_, 4'b0000);
            vec(0, e_, ~epc_, 4'b1111);
            vec(0, 0, ~epc_, 4'b1111);
            vec(0, e_, epc_, 4'b0101);
            vec(1, e_, epc_, 4'b0101);
            vec(0, 32'h1, epc_, 4'b0000);
            vec(0, 32'h0, epc_, 4'b1000);
        end
        // 5) random
        for (i = 0; i < 40000; i = i + 1) begin
            n = $urandom % 4;
            vec(($urandom % 6 == 0), rnd_exc($urandom), ($urandom % 4 == 0) ? pv[$urandom % 6] : $urandom,
                (n == 0) ? 4'b0000 : (n == 1) ? (4'b0001 << ($urandom % 4)) : $urandom);
        end
        @(posedge clk); #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
