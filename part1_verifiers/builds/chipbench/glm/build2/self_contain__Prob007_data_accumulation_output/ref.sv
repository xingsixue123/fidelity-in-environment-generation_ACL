module RefModule(
    input clk, rst_n, valid_a, ready_b, input [7:0] data_in,
    output logic ready_a, valid_b, output logic [9:0] data_out
);
    logic [1:0] cnt; logic [9:0] sum;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin cnt<=0; sum<=0; valid_b<=0; data_out<=0; ready_a<=0; end
        else begin
            valid_b <= 0;
            ready_a <= 1;
            if (valid_a && ready_a) begin
                data_out <= (cnt == 0) ? data_in : sum + data_in;
                sum <= (cnt == 0) ? data_in : sum + data_in;
                cnt <= cnt + 1;
                if (cnt == 3) begin valid_b <= 1; cnt <= 0; end
            end
            if (valid_b && !ready_b) begin ready_a <= 0; valid_b <= 1; end
            else if (cnt == 0 && valid_a && ready_a && !valid_b) ready_a <= 1;
        end
    end
endmodule
