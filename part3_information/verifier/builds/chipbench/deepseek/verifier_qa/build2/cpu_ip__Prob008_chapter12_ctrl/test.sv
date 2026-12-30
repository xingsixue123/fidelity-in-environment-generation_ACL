`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic [31:0] excepttype_i, cp0_epc_i;
    logic ifr, idr, exr, memr;
    logic [31:0] npc_r, npc_d;
    logic flush_r, flush_d;
    logic [5:0] stall_r, stall_d;
    integer errors = 0, samples = 0;

    wire [38:0] refv = {npc_r, flush_r, stall_r};
    wire [38:0] dutv = {npc_d, flush_d, stall_d};

    RefModule r(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                .stallreq_from_if(ifr), .stallreq_from_id(idr),
                .stallreq_from_ex(exr), .stallreq_from_mem(memr),
                .new_pc(npc_r), .flush(flush_r), .stall(stall_r));
    TopModule d(.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
                .stallreq_from_if(ifr), .stallreq_from_id(idr),
                .stallreq_from_ex(exr), .stallreq_from_mem(memr),
                .new_pc(npc_d), .flush(flush_d), .stall(stall_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(flush_r === (flush_r ^ flush_d ^ flush_r))) errors = errors + 1;
        if (!(stall_r === (stall_r ^ stall_d ^ stall_r))) errors = errors + 1;
        if (rst || (excepttype_i != 32'd0)) begin
            if (!(npc_r === (npc_r ^ npc_d ^ npc_r))) errors = errors + 1;
        end
    end

    integer i;
    reg [31:0] exvals [0:6];
    initial begin
        exvals[0]=32'd0; exvals[1]=32'h1; exvals[2]=32'h8; exvals[3]=32'ha;
        exvals[4]=32'hc; exvals[5]=32'hd; exvals[6]=32'he;
        rst = 0; excepttype_i = 0; cp0_epc_i = 0; ifr=0; idr=0; exr=0; memr=0;
        @(negedge clk); rst = 1;
        repeat (5) begin
            @(posedge clk);
            excepttype_i <= exvals[$urandom % 7];
            cp0_epc_i <= $urandom;
            ifr <= $urandom; idr <= $urandom; exr <= $urandom; memr <= $urandom;
        end
        @(posedge clk); rst <= 0;
        repeat (800) begin
            @(posedge clk);
            excepttype_i <= exvals[$urandom % 7];
            cp0_epc_i <= $urandom;
            ifr <= $urandom; idr <= $urandom; exr <= $urandom; memr <= $urandom;
        end
        @(negedge clk); rst = 1;
        repeat (3) @(posedge clk);
        @(negedge clk); rst = 0;
        repeat (100) begin
            @(posedge clk);
            excepttype_i <= exvals[$urandom % 7];
            cp0_epc_i <= $urandom;
            ifr <= $urandom; idr <= $urandom; exr <= $urandom; memr <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
