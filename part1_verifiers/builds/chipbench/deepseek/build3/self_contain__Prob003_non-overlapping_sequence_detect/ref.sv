module RefModule(
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    output reg  match,
    output reg  not_match
);
    localparam [1:0] NONE=2'd0, MATCH=2'd1, NOMATCH=2'd2;
    reg [5:0] bits;
    reg [2:0] cnt;
    reg [1:0] status;
    reg [5:0] next_bits;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bits <= 6'b0; cnt <= 3'd0; status <= NONE;
        end else begin
            case (status)
                MATCH, NOMATCH: begin
                    bits <= {data, 5'b0};
                    cnt <= 3'd1;
                    status <= NONE;
                end
                default: begin
                    next_bits = {bits[4:0], data};
                    bits <= next_bits;
                    if (cnt == 3'd5) begin
                        cnt <= 3'd0;
                        status <= (next_bits == 6'b011100) ? MATCH : NOMATCH;
                    end else begin
                        cnt <= cnt + 3'd1;
                    end
                end
            endcase
        end
    end

    always @* begin
        match     = rst_n && (status == MATCH);
        not_match = rst_n && (status == NOMATCH);
    end
endmodule
