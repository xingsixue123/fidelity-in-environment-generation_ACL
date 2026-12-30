module RefModule (
    input  wire clk,
    input  wire rst_n,
    output reg  data
);
    // mod-6 position counter; data is registered and shows pattern bit 'pos' one clock later
    localparam [5:0] SEQ = 6'b001011;      // SEQ[5] is output first
    reg [2:0] pos;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos  <= 3'd0;
            data <= 1'b0;
        end else begin
            data <= SEQ[3'd5 - pos];
            pos  <= (pos == 3'd5) ? 3'd0 : pos + 3'd1;
        end
    end
endmodule
