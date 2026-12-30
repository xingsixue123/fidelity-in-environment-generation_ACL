module RefModule(
    input clk, rst_n, pass_request,
    output logic [7:0] clock, output logic red, yellow, green
);
    typedef enum logic [1:0] {OFF,RED,GREEN,YELLOW} light_t;
    light_t state, next_state; logic [7:0] cnt, next_cnt; logic [1:0] boot_cnt;
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            state<=OFF; next_state<=OFF; cnt<=10; next_cnt<=10; boot_cnt<=3;
            red<=0; yellow<=0; green<=0; clock<=10;
        end else begin
            next_state = state;
            case(state)
                OFF: begin
                    if (boot_cnt == 1) begin next_state=RED; next_cnt=10; boot_cnt<=0; end
                    else begin next_cnt=cnt-1; boot_cnt<=boot_cnt-1; end
                end
                RED: begin next_cnt = (cnt==1)?60:cnt-1; if(cnt==1) next_state=GREEN; end
                GREEN: begin
                    if(pass_request && cnt>10) next_cnt=10;
                    else next_cnt = (cnt==1)?5:cnt-1;
                    if(cnt==1) next_state=YELLOW;
                end
                YELLOW: begin next_cnt = (cnt==1)?10:cnt-1; if(cnt==1) next_state=RED; end
            endcase
            state <= next_state;
            cnt <= next_cnt;
            if (boot_cnt != 0) begin
                red<=0; yellow<=0; green<=0; clock<=cnt-1;
                if (boot_cnt == 1) begin red<=1; clock<=10; end
            end else begin
                red <= (next_state==RED); yellow <= (next_state==YELLOW); green <= (next_state==GREEN);
                clock <= next_cnt;
            end
        end
    end
endmodule
