module RefModule (
    input            clk,
    input            rst_n,
    input            set,
    input      [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    reg [3:0] num_int;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            num_int <= 4'd0;
        end else if (set) begin
            num_int <= set_num;
        end else begin
            num_int <= num_int + 4'd1;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            number <= num_int;
            zero   <= (num_int == 4'd0);
        end
    end

endmodule
