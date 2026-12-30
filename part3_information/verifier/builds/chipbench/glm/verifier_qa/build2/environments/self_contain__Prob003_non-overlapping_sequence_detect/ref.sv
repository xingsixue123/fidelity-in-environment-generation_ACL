module RefModule(input clk, input rst_n, input data, output match, output not_match);
localparam IDLE=2'd0, RUN=2'd1, GOOD=2'd2, BAD=2'd3;
reg [1:0] state;
reg [5:0] group;
reg [2:0] index;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        state <= IDLE; group <= 6'd0; index <= 3'd0;
    end else if (state == RUN) begin
        group <= {group[4:0], data};
        if (index == 3'd5) begin
            state <= (({group[4:0], data}) == 6'b011100) ? GOOD : BAD;
            index <= 3'd0;
        end else index <= index + 1'b1;
    end else begin
        state <= RUN; group <= {5'd0, data}; index <= 3'd1;
    end
end
assign match = rst_n && (state == GOOD);
assign not_match = rst_n && (state == BAD);
endmodule
