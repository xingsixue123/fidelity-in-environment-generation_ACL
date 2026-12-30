`default_nettype wire
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] SEQ = 6'b011100;   // SEQ[5] is the first bit of a group
    reg [2:0] pos;       // index of the next bit within the current 6-bit group
    reg       ok;        // all bits of the current group so far matched
    reg [1:0] res;       // 0: none, 1: group matched, 2: group did not match

    wire exp_bit = SEQ[5 - pos];
    wire ok_next = ((pos == 3'd0) ? 1'b1 : ok) & (data == exp_bit);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos <= 3'd0; ok <= 1'b0; res <= 2'd0;
        end else begin
            ok <= ok_next;
            if (pos == 3'd5) begin
                pos <= 3'd0;
                res <= ok_next ? 2'd1 : 2'd2;
            end else begin
                pos <= pos + 3'd1;
                res <= 2'd0;
            end
        end
    end

    always @(*) begin
        if (!rst_n) begin
            match = 1'b0; not_match = 1'b0;
        end else begin
            match     = (res == 2'd1);
            not_match = (res == 2'd2);
        end
    end
endmodule
