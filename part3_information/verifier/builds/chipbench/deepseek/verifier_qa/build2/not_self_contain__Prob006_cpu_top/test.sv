`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic reset_n;
    wire [15:0] data;
    wire readM_r, readM_d;
    wire [15:0] addr_r, addr_d, num_r, num_d, outp_r, outp_d;

    assign data = readM_r ? mem[addr_r] : (readM_d ? mem[addr_d] : 16'bz);

    reg [15:0] mem [0:255];
    integer i;
    initial begin
        for (i = 0; i < 256; i = i + 1) mem[i] = 16'h0000;
        mem[0]  = 16'h4105; // ADI r1, r0, 5
        mem[1]  = 16'h4203; // ADI r2, r0, 3
        mem[2]  = 16'h6301; // LHI r3, 1
        mem[3]  = 16'h5E0F; // ORI r2, r3, 0x0F
        mem[4]  = 16'hF600; // ADD r0, r1, r2
        mem[5]  = 16'hF681; // SUB r2, r1, r2
        mem[6]  = 16'hF6C3; // ORR r3, r1, r2
        mem[7]  = 16'hF41C; // WWD r1
        mem[8]  = 16'h1602; // BEQ r1, r2, +2 (not taken)
        mem[9]  = 16'h1501; // BEQ r1, r1, +1 (taken -> 10)
        mem[10] = 16'h900A; // JMP 10 (endless)
    end

    RefModule r(.readM(readM_r), .address(addr_r), .data(data), .inputReady(1'b1),
                .reset_n(reset_n), .clk(clk), .num_inst(num_r), .output_port(outp_r));
    TopModule d(.readM(readM_d), .address(addr_d), .data(data), .inputReady(1'b1),
                .reset_n(reset_n), .clk(clk), .num_inst(num_d), .output_port(outp_d));

    integer errors = 0, samples = 0;
    always @(posedge clk) begin
        samples = samples + 1;
        if (!(readM_r === readM_d)) errors = errors + 1;
        if (!(addr_r === addr_d)) errors = errors + 1;
        if (!(num_r === num_d)) errors = errors + 1;
        if ((outp_r === 16'bz) || (outp_d === 16'bz)) begin
            if (!(outp_r === outp_d)) errors = errors + 1;
        end else if (!(outp_r === (outp_r ^ outp_d ^ outp_r))) begin
            errors = errors + 1;
        end
    end

    initial begin
        reset_n = 0;
        repeat (4) @(posedge clk);
        @(negedge clk); reset_n = 1;
        repeat (150) @(posedge clk);
        @(negedge clk); reset_n = 0;
        repeat (4) @(posedge clk);
        @(negedge clk); reset_n = 1;
        repeat (150) @(posedge clk);
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
