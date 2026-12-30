module RefModule(
    input clk,
    input rst_n,
    input data,
    output reg match,
    output reg not_match
);
    reg [2:0] cnt;
    reg good;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0; good <= 1'b1; match <= 1'b0; not_match <= 1'b0;
        end else begin
            match <= 1'b0;
            not_match <= 1'b0;
            if (cnt == 3'd5) begin
                if (good && (data == 1'b0)) match <= 1'b1;
                else not_match <= 1'b1;
                cnt <= 3'd0;
                good <= 1'b1;
            end else begin
                case (cnt)
                    3'd0: good <= good && (data == 1'b0);
                    3'd1: good <= good && (data == 1'b1);
                    3'd2: good <= good && (data == 1'b1);
                    3'd3: good <= good && (data == 1'b1);
                    3'd4: good <= good && (data == 1'b0);
                    default: good <= good;
                endcase
                cnt <= cnt + 1'b1;
            end
        end
    end
endmodule
