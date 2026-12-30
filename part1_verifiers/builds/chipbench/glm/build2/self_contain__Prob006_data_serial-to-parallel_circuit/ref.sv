module RefModule(
    input clk, rst_n, valid_a, data_a,
    output logic ready_a, valid_b, output logic [5:0] data_b
);
    logic [2:0] cnt; logic [5:0] shift;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin ready_a<=0; valid_b<=0; data_b<=0; cnt<=0; shift<=0; end
        else begin
            ready_a <= 1;
            valid_b <= 0;
            if (valid_a && ready_a) begin
                if (cnt == 5) begin data_b <= {shift[4:0],data_a}; valid_b <= 1; cnt <= 0; end
                else begin shift <= {shift[4:0],data_a}; cnt <= cnt+1; end
            end
        end
    end
endmodule
