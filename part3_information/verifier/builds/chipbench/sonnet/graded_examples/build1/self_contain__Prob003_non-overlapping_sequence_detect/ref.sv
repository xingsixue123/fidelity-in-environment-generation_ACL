`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] TARGET = 6'b011100;

    // state: number of bits of the current 6-bit group already received (0..5),
    // 6 = a group has just been completed (the result pulse is shown in this state), and "all received bits matched so far"
    reg [2:0] cnt;
    reg       ok;

    wire [2:0] pos = (cnt == 3'd6) ? 3'd0 : cnt;     // index (0 = first/oldest bit) of the bit received at the next edge
    wire       exp_bit = TARGET[3'd5 - pos];

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            ok  <= 1'b1;
        end else begin
            cnt <= pos + 3'd1;
            ok  <= ((pos == 3'd0) ? 1'b1 : ok) & (data == exp_bit);
        end
    end

    // Moore outputs: function of the state only (and forced to 0 while rst_n is low)
    always @(*) begin
        match     = 1'b0;
        not_match = 1'b0;
        if (rst_n && cnt == 3'd6) begin
            match     = ok;
            not_match = ~ok;
        end
    end
endmodule
