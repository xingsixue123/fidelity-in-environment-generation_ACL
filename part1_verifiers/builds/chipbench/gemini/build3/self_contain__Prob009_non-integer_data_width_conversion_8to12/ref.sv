module RefModule (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        valid_in,
    input  wire [7:0]  data_in,
    output reg         valid_out,
    output reg  [11:0] data_out
);

    reg [1:0] cnt;
    reg [7:0] data_lock;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt       <= 2'd0;
            data_lock <= 8'd0;
            valid_out <= 1'b0;
            data_out  <= 12'd0;
        end else if (valid_in) begin
            case (cnt)
                2'd0: begin
                    data_lock <= data_in;
                    valid_out <= 1'b0;
                    cnt       <= 2'd1;
                end
                2'd1: begin
                    data_out  <= {data_lock, data_in[7:4]};
                    data_lock <= data_in;
                    valid_out <= 1'b1;
                    cnt       <= 2'd2;
                end
                2'd2: begin
                    data_out  <= {data_lock[3:0], data_in};
                    valid_out <= 1'b1;
                    cnt       <= 2'd0;
                end
                default: begin
                    valid_out <= 1'b0;
                    cnt       <= 2'd0;
                end
            endcase
        end else begin
            valid_out <= 1'b0;
        end
    end

endmodule
